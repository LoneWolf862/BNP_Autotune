"""Score the X-only leg of the V0.2 SW_6 chart using observed reference edges."""
import csv
from dataclasses import dataclass
import json
import math
from pathlib import Path

from .plc_record import FIELDS, record

PROFILE = "bnp-sw6-x-v1"
PROGRAM = "Program:MainProgram."
GAINS = tuple(f"{axis}_{term}" for axis in ("X", "Y")
              for term in ("kp", "ki", "kd", "PreFilter", "PostFilter"))
SETTINGS = (*GAINS, "Y_Offset")
SWITCHES = ("SW_1", "SW_2", "SW_3", "SW_4", "SW_5", "SW_6", "E_STOP")
ALARMS = ("LAMP_5_G", "LAMP_6_B", "LAMP_7_Y", "LAMP_8_R")
BOOLS = ("HOA", *SWITCHES, *ALARMS)
TAGS = dict(zip(FIELDS, (PROGRAM + t for t in ("X_ref", "X_pos", "Y_ref", "Y_pos"))))
TAGS.update({t: PROGRAM + t for t in (*SETTINGS, "HOA")})
TAGS.update({t: t for t in (*SWITCHES, *ALARMS)})
LIMIT_TAGS = {f"{axis}_limit_{member}": f"{PROGRAM}{block}.{member}"
              for axis, block in (("X", "HLL_01"), ("Y", "HLL_02"))
              for member in ("In", "Out", "LowLimit", "HighLimit")}
AUTO_PATTERN = dict(HOA=1, SW_1=1, SW_2=1, SW_3=0, SW_4=0, SW_5=0, SW_6=1, E_STOP=0)
DWELL = 3.0


def record_pattern(plc, output, duration, period, unit, revision, leg_count=None, command_traces=False):
    if leg_count is not None and leg_count < 1:
        raise ValueError("Requested leg count must be positive")
    catalogue = {name.casefold(): name for name in plc.tags}
    fields = TAGS | LIMIT_TAGS if command_traces else TAGS
    tags = [catalogue.get(name.casefold(), name) for name in fields.values()]
    prior = None
    pending = False
    observed = 0

    def reached_count(row):
        nonlocal prior, pending, observed
        if prior and at(prior, 6.3, -6) and at(row, -6, -6):
            pending = True
        elif pending and not at(row, -6, -6):
            if at(row, -6, 6.2):
                observed += 1
            pending = False
        prior = row
        return observed >= leg_count

    return record(plc, tags, output, duration, period, unit, revision, fields=tuple(fields),
                  bool_fields=BOOLS, profile=PROFILE,
                  stop_after_sample=reached_count if leg_count else None)


def at(row, x, y):
    return abs(row["x_setpoint"] - x) < 0.0001 and abs(row["y_setpoint"] - y) < 0.0001


@dataclass
class Capture:
    path: Path
    metadata: dict
    legs: list
    issues: list


def score_leg(rows, max_gap):
    # Include the last sample before the X edge and first sample after the Y edge.
    before, first, last, after = rows[0], rows[1], rows[-2], rows[-1]
    if any(row[key] != val for row in rows for key, val in AUTO_PATTERN.items()):
        raise ValueError("Auto, axis enables, E-stop input or pattern selection changed")
    if any(row[key] for row in rows for key in ALARMS):
        raise ValueError("an X or Y output-limit alarm was observed")
    if any(row[key] != before[key] for row in rows for key in SETTINGS):
        raise ValueError("applied tuning or Y offset changed during the leg")
    if any(b["read_end_s"] - a["read_start_s"] > max_gap for a, b in zip(rows, rows[1:])):
        raise ValueError("polling gap or grouped read exceeded the allowed timing window")
    if abs(before["x_position"] - 6.3) >= .4 or abs(before["y_position"] + 6) >= .6:
        raise ValueError("the observation immediately before the X edge was outside the start band")
    # Actual edges can occur anywhere between the bounding grouped-read timestamps.
    shortest = last["read_start_s"] - first["read_end_s"]
    longest = after["read_end_s"] - before["read_start_s"]
    if longest < DWELL:
        raise ValueError("observed advance is incompatible with the chart's three-second dwell")
    window = rows[1:-1]
    return {
        "edge_time_s": (before["time_s"] + first["time_s"]) / 2,
        "leg_s": (shortest + longest) / 2,
        "settle_estimate_s": max(0.0, (shortest + longest) / 2 - DWELL),
        "settle_interval_s": [max(0.0, shortest - DWELL), longest - DWELL],
        "peak_y_error": max(abs(row["y_position"] + 6) for row in window),
        "x_overshoot": max(0.0, max(-6 - row["x_position"] for row in window)),
        "settings": {key: first[key] for key in SETTINGS},
    }


def capture_metadata(folder, max_gap):
    if not math.isfinite(max_gap) or max_gap <= 0:
        raise ValueError("The maximum timing window must be finite and positive")
    meta = json.loads((folder / "trial.json").read_text(encoding="utf-8"))
    if meta.get("capture_profile") != PROFILE:
        raise ValueError(f"{folder} needs a pattern-record capture")
    return meta


def capture_rows(folder):
    with (folder / "trial.csv").open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        columns = ("time_s", "read_start_s", "read_end_s", *TAGS)
        if not set(columns).issubset(reader.fieldnames or ()):
            raise ValueError(f"{folder} is missing required capture channels")
        previous = None
        for count, raw in enumerate(reader, 1):
            try:
                row = {key: float(raw[key]) for key in columns}
                if not all(map(math.isfinite, row.values())) or any(row[key] not in (0, 1) for key in BOOLS):
                    raise ValueError("invalid channel value")
                if not 0 <= row["read_start_s"] <= row["time_s"] <= row["read_end_s"]:
                    raise ValueError("invalid group timestamps")
                if previous and (row["time_s"] <= previous["time_s"] or
                                 row["read_start_s"] < previous["read_end_s"]):
                    raise ValueError("nonmonotonic group timestamps")
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{folder} sample {count}: {exc}") from exc
            yield row
            previous = row


def score_capture(folder, max_gap=.15):
    folder = Path(folder)
    meta = capture_metadata(folder, max_gap)
    issues, legs = [], []
    if meta.get("trial_outcome") != "recorded":
        issues.append("acquisition was interrupted")
    previous, pending, count = None, [], 0
    initial_settings = None
    changed_settings = False
    for count, row in enumerate(capture_rows(folder), 1):
        current_settings = tuple(row[k] for k in SETTINGS)
        if initial_settings is None:
            initial_settings = current_settings
        elif current_settings != initial_settings:
            changed_settings = True
        if pending:
            pending.append(row)
            if not at(row, -6, -6):
                try:
                    if not at(row, -6, 6.2):
                        raise ValueError("unexpected exit reference")
                    legs.append(score_leg(pending, max_gap))
                except ValueError as exc:
                    issues.append(f'X edge near {pending[1]["time_s"]:.2f} s: {exc}')
                pending = []
        elif previous and at(previous, 6.3, -6) and at(row, -6, -6):
            pending = [previous, row]
        previous = row
    if pending:
        issues.append("recording ended during a target leg; record through the next Y move")
    if count != meta.get("sample_count"):
        issues.append("CSV length differs from the saved acquisition count")
    if changed_settings:
        issues.append("settings changed within the recording; use a fresh capture per configuration")
    if not legs and not issues:
        issues.append("no complete 6.3 to -6 X leg followed by the 6.2 Y target")
    return Capture(folder, meta, legs, issues)
