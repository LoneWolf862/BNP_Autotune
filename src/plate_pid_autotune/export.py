"""Versioned JSON and a one-row flattened CSV, with explicit missing values."""
from __future__ import annotations

import csv
import json
from pathlib import Path

EFFORT_FIELDS = ("baseline_v", "baseline_source", "integrated_squared_deviation_v2_s",
                 "rms_deviation_v", "peak_deviation_v", "limits_v", "at_or_beyond_limit_samples",
                 "outside_limit_samples")
CROSS_AXIS_FIELDS = ("position_unit", "baseline_position", "peak_motion_from_baseline",
                     "rms_motion_from_baseline", "baseline_tracking_error", "pre_step_rms_tracking_error",
                     "post_step_rms_tracking_error", "peak_abs_tracking_error", "peak_tracking_error_change",
                     "reference_changed")


def _flatten(value: dict, prefix: str = "") -> dict:
    flat = {}
    for key, item in value.items():
        name = f"{prefix}.{key}" if prefix else key
        if isinstance(item, dict):
            flat.update(_flatten(item, name))
        elif isinstance(item, list):
            flat[name] = json.dumps(item, allow_nan=False)
        else:
            flat[name] = item
    return flat


def validate_output_paths(paths: list[Path], inputs: tuple[Path, ...]) -> None:
    """Protect raw inputs, including symlinks and hard links, before any write."""
    for index, path in enumerate(paths):
        for source in inputs:
            if path.resolve() == source.resolve() or (path.exists() and path.samefile(source)):
                raise ValueError(f"Output would overwrite raw input: {path}")
        for other in paths[:index]:
            if path.resolve() == other.resolve() or (path.exists() and other.exists() and path.samefile(other)):
                raise ValueError(f"Output paths refer to the same file: {path} and {other}")


def export_report(report: dict, directory: str | Path, inputs: tuple[Path, ...] = ()) -> tuple[Path, Path]:
    directory = Path(directory)
    json_path, csv_path = directory / "metrics.json", directory / "metrics.csv"
    validate_output_paths([json_path, csv_path], inputs)
    encoded = json.dumps(report, indent=2, allow_nan=False) + "\n"
    directory.mkdir(parents=True, exist_ok=True)
    json_path.write_text(encoded, encoding="utf-8")
    # Keep CSV headers stable when optional signals or metadata keys differ.
    csv_report = dict(report)
    csv_report["metrics"] = dict(report.get("metrics", {}))
    for group, fields in (("control_effort_x", EFFORT_FIELDS), ("control_effort_y", EFFORT_FIELDS),
                          ("cross_axis_y", CROSS_AXIS_FIELDS)):
        if csv_report["metrics"].get(group) is None:
            csv_report["metrics"][group] = dict.fromkeys(fields)
    csv_report["metadata"] = json.dumps(report.get("metadata", {}), allow_nan=False, sort_keys=True)
    flattened = _flatten(csv_report)
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(flattened))
        writer.writeheader()
        writer.writerow(flattened)
    return json_path, csv_path
