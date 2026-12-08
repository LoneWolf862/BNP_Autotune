"""Strict CSV/JSON import. Raw inputs are only ever opened for reading."""
from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path
from types import MappingProxyType

import numpy as np

from .models import Trial

REQUIRED = ("time_s", "x_setpoint", "x_position")
OPTIONAL = ("y_setpoint", "y_position", "x_servo_v", "y_servo_v")


def load_rows(filename: str | Path) -> list[dict[str, float | None]]:
    """Parse supported columns; blank optional cells remain explicitly missing."""
    with Path(filename).open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream, strict=True)
        names = reader.fieldnames or []
        if len(names) != len(set(names)):
            raise ValueError("Duplicate CSV column names")
        missing = [name for name in REQUIRED if name not in names]
        if missing:
            raise ValueError(f"Missing required columns: {', '.join(missing)}")
        rows = []
        last_time = -math.inf
        for record in reader:
            line = reader.line_num
            if None in record or any(value is None for value in record.values()):
                raise ValueError(f"Wrong number of fields on CSV line {line}")
            values = {}
            for name in (*REQUIRED, *OPTIONAL):
                if name not in record:
                    continue
                raw = record[name].strip()
                if not raw and name in OPTIONAL:
                    values[name] = None
                    continue
                try:
                    value = float(raw)
                except ValueError as exc:
                    raise ValueError(f"Invalid numeric data in {name} on CSV line {line}") from exc
                if not math.isfinite(value):
                    raise ValueError(f"Non-finite numeric data in {name} on CSV line {line}")
                values[name] = value
            if values["time_s"] < 0 or values["time_s"] <= last_time:
                raise ValueError(f"Timestamps must be nonnegative and strictly increasing (CSV line {line})")
            last_time = values["time_s"]
            rows.append(values)
    if len(rows) < 4:
        raise ValueError("Need at least four samples (two before and two at/after the step)")
    return rows


def _number(value: object, name: str) -> float:
    try:
        valid = not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)
    except OverflowError:
        valid = False
    if not valid:
        raise ValueError(f"Metadata {name} must be a finite number")
    return float(value)


def _reject_constant(value: str) -> None:
    raise ValueError(f"Non-finite JSON constant: {value}")


def load_metadata(path: Path | None) -> dict:
    if path is None:
        return {}
    with path.open(encoding="utf-8-sig") as stream:
        metadata = json.load(stream, parse_constant=_reject_constant)
    if not isinstance(metadata, dict):
        raise ValueError("Trial metadata must be a JSON object")
    if metadata.get("source", "unknown") not in ("synthetic", "experimental", "unknown"):
        raise ValueError("Metadata source must be synthetic, experimental, or unknown")
    if metadata.get("active_axis", "x") != "x":
        raise ValueError("Phase 1 analyzes X steps only; active_axis must be x")
    for name in ("trial_id", "position_unit", "x_position_unit", "y_position_unit",
                 "controller_revision", "position_sign_convention"):
        value = metadata.get(name)
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise ValueError(f"Metadata {name} must be a nonempty string or null")
    for name in ("nominal_sample_period_s", "kp_x", "kd_x", "ki_x", "kp_y", "kd_y", "ki_y",
                 "step_start_s", "step_magnitude", "x_servo_baseline_v", "y_servo_baseline_v"):
        value = metadata.get(name)
        if value is not None:
            value = _number(value, name)
            if name == "nominal_sample_period_s" and value <= 0:
                raise ValueError("Metadata nominal_sample_period_s must be positive")
    for axis in ("x", "y"):
        name = f"{axis}_servo_limits_v"
        limits = metadata.get(name)
        if limits is not None:
            if not isinstance(limits, list) or len(limits) != 2:
                raise ValueError(f"Metadata {name} must be [lower, upper]")
            low, high = (_number(v, name) for v in limits)
            if low >= high:
                raise ValueError(f"Metadata {name} must have lower < upper")
    # Reject overflowed JSON numbers even in user-defined metadata.
    try:
        json.dumps(metadata, allow_nan=False)
    except ValueError as exc:
        raise ValueError("Metadata contains a non-finite number") from exc
    return metadata


def load_trial(filename: str | Path, metadata_path: str | Path | None = None) -> Trial:
    path = Path(filename).resolve()
    rows = load_rows(path)
    companion = Path(metadata_path).resolve() if metadata_path is not None else path.with_suffix(".json")
    if metadata_path is None and not companion.exists():
        companion = None
    metadata = load_metadata(companion)
    flags = []
    if metadata.get("acquisition") == "host_poll":
        flags.append("pc_timed_tag_observations")
    if metadata.get("trial_outcome") in ("aborted", "interrupted"):
        flags.append("incomplete_trial_exclude_from_comparisons")
    channels = {}
    for name in (*REQUIRED, *OPTIONAL):
        if name not in rows[0]:
            continue
        if any(row[name] is None for row in rows):
            flags.append(f"incomplete_optional_channel:{name}")
            continue
        values = np.array([row[name] for row in rows], dtype=float)
        values.setflags(write=False)
        channels[name] = values
    if companion is None:
        flags.append("metadata_missing")
    if metadata.get("source", "unknown") == "unknown":
        flags.append("source_unknown")
    for axis in ("x", "y"):
        if f"{axis}_position" in channels and not (
            metadata.get(f"{axis}_position_unit") or metadata.get("position_unit")
        ):
            flags.append(f"position_unit_unknown:{axis}")
    paths = (path,) if companion is None else (path, companion)
    return Trial(MappingProxyType(channels), MappingProxyType(metadata), tuple(flags), paths,
                 tuple(hashlib.sha256(p.read_bytes()).hexdigest() for p in paths))
