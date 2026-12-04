"""Module entry point; legacy starter imports remain available."""
from .cli import main
from .io import load_rows
from .models import Trial
from .steps import detect_step


def summary(rows: list[dict]) -> dict:
    """Compatibility with the original five-field starter inspection."""
    import numpy as np

    trial = Trial({key: np.array([row[key] for row in rows])
                   for key in ("time_s", "x_setpoint", "x_position")}, {})
    step = detect_step(trial)
    return {"samples": float(len(rows)), "step_time_s": step.time_s,
            "step_amplitude": step.amplitude, "final_position": rows[-1]["x_position"],
            "final_sample_error": step.target_reference - rows[-1]["x_position"]}


if __name__ == "__main__":
    raise SystemExit(main())
