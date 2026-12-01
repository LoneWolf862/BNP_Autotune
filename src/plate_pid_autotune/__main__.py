"""Simple offline CSV inspection CLI. Not a hardware tuner."""
from __future__ import annotations
import csv
import math
import sys
from pathlib import Path

REQUIRED = ("time_s", "x_setpoint", "x_position")


def load_rows(filename: str) -> list[dict[str, float]]:
    path = Path(filename)
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames or any(k not in reader.fieldnames for k in REQUIRED):
            raise ValueError(f"Missing required columns: {', '.join(REQUIRED)}")
        rows: list[dict[str, float]] = []
        last_time = float("-inf")
        for line, record in enumerate(reader, start=2):
            try:
                values = {k: float(record[k]) for k in REQUIRED}
            except (ValueError, TypeError, KeyError) as exc:
                raise ValueError(f"Invalid numeric data on CSV line {line}") from exc
            if not all(math.isfinite(v) for v in values.values()):
                raise ValueError(f"Non-finite numeric data on CSV line {line}")
            if values["time_s"] <= last_time:
                raise ValueError(f"Timestamps must be increasing (CSV line {line})")
            last_time = values["time_s"]
            rows.append(values)
    if len(rows) < 4:
        raise ValueError("Need at least four samples for preliminary inspection")
    return rows


def summary(rows: list[dict[str, float]]) -> dict[str, float]:
    # This is illustrative inspection only; complete step metrics are a later milestone.
    initial_ref = rows[0]["x_setpoint"]
    end_ref = rows[-1]["x_setpoint"]
    amplitude = end_ref - initial_ref
    if amplitude == 0:
        raise ValueError("No nonzero setpoint change detected")
    step_index = next((i for i, r in enumerate(rows) if r["x_setpoint"] != initial_ref), None)
    if step_index is None:
        raise ValueError("No step event detected")
    return {
        "samples": float(len(rows)),
        "step_time_s": rows[step_index]["time_s"],
        "step_amplitude": amplitude,
        "final_position": rows[-1]["x_position"],
        "final_sample_error": end_ref - rows[-1]["x_position"],
    }


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python -m plate_pid_autotune PATH/TO/TRIAL.csv", file=sys.stderr)
        return 2
    try:
        info = summary(load_rows(sys.argv[1]))
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print("Preliminary synthetic/recorded CSV inspection (units require metadata):")
    for name, value in info.items():
        print(f"  {name}: {value:g}")
    print("Not a complete PID performance report; no controller or ML integration.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
