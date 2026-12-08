"""PC side of the supervised BNP v1 trial interface (docs/PLC_TRIAL.md)."""
from __future__ import annotations

import csv
import json
import math
import struct
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

STATES = ("idle", "armed", "running", "complete", "aborted")
PARAMETERS = ("Kp", "Kd", "PreFilter", "PostFilter")
CHANNELS = {
    "time_s": "BNP_TimeUs",
    "x_setpoint": "BNP_XRef",
    "x_position": "BNP_XPos",
    "y_setpoint": "BNP_YRef",
    "y_position": "BNP_YPos",
}
MAX_SAMPLES = 65536


def identity(plc):
    fields = ("product_name", "product_code", "revision", "serial", "name")
    return {key: plc.info.get(key) for key in fields}


@contextmanager
def capture_directory(output):
    """Publish CSV and metadata as a pair, preserving previous captures."""
    output = Path(output)
    if output.exists():
        raise FileExistsError(f"Raw destination already exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp_dir:
        staged = Path(temp_dir) / "trial"
        staged.mkdir()
        yield staged
        staged.rename(output)


def write_metadata(folder, metadata):
    (folder / "trial.json").write_text(json.dumps(metadata, indent=2, allow_nan=False) + "\n",
                                       encoding="utf-8")


def read(plc, tag):
    reply = plc.read(tag)
    if reply.error is not None:
        raise ValueError(f"Read {tag}: {reply.error}")
    return reply.value


def array(plc, tag, count, start=0):
    value = read(plc, f"{tag}[{start}]{{{count}}}")
    if count == 1 and not isinstance(value, list):
        value = [value]
    if not isinstance(value, list) or len(value) != count:
        raise ValueError(f"Expected {count} elements from {tag} at {start}")
    return value


def status(plc):
    version, arm_id, state, fault = array(plc, "BNP_Status", 4)
    if (any(type(v) is not int for v in (version, arm_id, state, fault))
            or version != 1 or not 0 <= state < len(STATES)
            or arm_id < 0 or (state != 0 and arm_id == 0)):
        raise ValueError("Invalid BNP_Status or unsupported interface version")
    return arm_id, STATES[state], fault


def real(value):
    """Use the same binary32 values as the PLC for request/echo comparison."""
    if type(value) not in (float, int) or not math.isfinite(value):
        raise ValueError("Expected a finite Logix REAL")
    try:
        return struct.unpack("<f", struct.pack("<f", value))[0]
    except OverflowError as exc:
        raise ValueError("Value outside Logix REAL range") from exc


def step(plc, arm_id, target_x, tuning):
    params = tuning if tuning is not None else (0.0,) * 4
    request = dict(zip(PARAMETERS, map(real, params), strict=True))
    request.update(ArmId=arm_id, ChangeTuning=int(tuning is not None), TargetX=real(target_x))
    if arm_id <= 0 or status(plc) != (arm_id, "armed", 0):
        raise ValueError("PLC must be locally armed with this exact ID and have no fault")
    # The UDT is one small write. A transport error can still mean the PLC got it.
    reply = plc.write("BNP_Request", request)
    if reply.error is not None:
        raise ValueError(f"Write BNP_Request: {reply.error}")
    deadline = time.monotonic() + 5
    while True:
        current, state, fault = status(plc)
        if current != arm_id or state not in ("armed", "running", "complete") or fault:
            raise ValueError(f"Trial {arm_id}: PLC ID {current}, state {state}, fault {fault}")
        if state != "armed":
            if read(plc, "BNP_Accepted") != request:
                raise ValueError("Accepted parameters differ from the submitted request")
            return state
        if time.monotonic() >= deadline:
            raise ValueError("Acknowledgement timed out")
        time.sleep(0.1)


def fetch(plc, arm_id, output, unit=None, project_revision=None):
    """Retrieve one frozen generation and publish its two raw files together."""
    snapshot = status(plc)
    current, state, fault = snapshot
    if current != arm_id or state not in ("complete", "aborted"):
        raise ValueError(f"No frozen trial for {arm_id}: PLC ID {current}, state {state}")
    count = read(plc, "BNP_Count")
    period = read(plc, "BNP_PeriodUs")
    if type(count) is not int or not 0 <= count <= MAX_SAMPLES or (state == "complete" and count < 4):
        raise ValueError(f"Invalid frozen sample count: {count}")
    if type(period) is not int or period <= 0 or (state == "complete" and fault):
        raise ValueError("Invalid frozen sample period or complete status with a fault")
    accepted = read(plc, "BNP_Accepted")
    if not isinstance(accepted, dict) or accepted.get("ArmId") != arm_id:
        raise ValueError("Frozen request ID mismatch")
    applied = {}
    if count:
        values = array(plc, "BNP_Applied", 8)
        keys = ("kp_x", "kd_x", "pre_filter_x", "post_filter_x",
                "kp_y", "kd_y", "pre_filter_y", "post_filter_y")
        applied = dict(zip(keys, map(real, values), strict=True))
    metadata = dict(trial_id=f"arm-{arm_id}", source="experimental", active_axis="x",
                    acquisition="plc_buffer", time_source="PLC elapsed microseconds",
                    interface_version=1, position_unit=unit, controller_revision=project_revision,
                    controller=identity(plc), requested=accepted, trial_outcome=state,
                    fault_code=fault, sample_count=count, nominal_sample_period_s=period / 1e6,
                    retrieved_utc=datetime.now(timezone.utc).isoformat(), **applied)
    with capture_directory(output) as staged:
        previous_us = -1
        with (staged / "trial.csv").open("x", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(CHANNELS)
            for start in range(0, count, 256):
                size = min(256, count - start)
                columns = [array(plc, tag, size, start) for tag in CHANNELS.values()]
                for micros, *positions in zip(*columns, strict=True):
                    if type(micros) is not int or micros <= previous_us:
                        raise ValueError("PLC elapsed timestamps must be nonnegative and increasing")
                    writer.writerow((micros / 1e6, *map(real, positions)))
                    previous_us = micros
        if status(plc) != snapshot:
            raise ValueError("PLC trial changed during retrieval. Discarded mixed recording.")
        write_metadata(staged, metadata)
    return state, count
