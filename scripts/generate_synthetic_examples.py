"""Reproduce analytic test curves; these are NOT a calibrated apparatus simulation."""
import csv
import json
import math
from pathlib import Path

DESTINATION = Path(__file__).resolve().parents[1] / "data/examples"


def generate() -> None:
    for name, direction, damping in (("positive", 1, .55), ("negative", -1, .55), ("nonsettling", 1, 0.0)):
        path = DESTINATION / f"synthetic_{name}.csv"
        with path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(("time_s", "x_setpoint", "x_position", "y_setpoint", "y_position", "x_servo_v", "y_servo_v"))
            for i in range(161):
                time = i * .05
                tau = max(0, time - 1)
                frequency = 4.0
                damped_frequency = frequency * math.sqrt(1 - damping**2)
                envelope = math.exp(-damping * frequency * tau)
                progress = 1 - envelope * (math.cos(damped_frequency * tau)
                                          + damping / math.sqrt(1 - damping**2) * math.sin(damped_frequency * tau))
                y = .06 * math.exp(-tau) * math.sin(3 * tau)
                x_voltage = 3 + direction * .4 * envelope * math.cos(damped_frequency * tau) if time >= 1 else 3
                row = (time, direction if time >= 1 else 0, direction * progress,
                       0, direction * y, x_voltage, 3.2 - direction * y)
                writer.writerow([f"{value:.9f}" for value in row])
        metadata = {
            "trial_id": f"synthetic-{name}", "source": "synthetic", "active_axis": "x",
            "position_unit": "cm", "position_sign_convention": "Synthetic coordinates; positive reference increases position",
            "nominal_sample_period_s": .05, "step_start_s": 1.0, "step_magnitude": direction,
            "kp_x": None, "kd_x": None, "kp_y": None, "kd_y": None,
            "controller_revision": "synthetic-analytic-curves-v1",
            "notes": "Analytic illustration only. Voltage biases, timing and response shape are invented test fixtures, not hardware calibration or PD gain results.",
        }
        path.with_suffix(".json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    generate()
