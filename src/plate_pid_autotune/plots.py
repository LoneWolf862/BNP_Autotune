"""Matplotlib engineering plots using the unmodified recorded timestamps."""
from __future__ import annotations

from pathlib import Path

from .export import validate_output_paths
from .models import Trial


def plot_trial(trial: Trial, report: dict, path: str | Path) -> Path:
    # Import here so numerical analysis and --no-plot do not load a GUI backend.
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    path = Path(path)
    validate_output_paths([path], trial.input_paths)
    channels = trial.channels
    time = channels["time_s"]
    has_y = "y_position" in channels or "y_setpoint" in channels
    has_servo = "x_servo_v" in channels or "y_servo_v" in channels
    count = 1 + int(has_y) + int(has_servo)
    fig = Figure(figsize=(11, 3.1 * count + 0.8), layout="constrained")
    FigureCanvasAgg(fig)
    axes = fig.subplots(count, 1, sharex=True, squeeze=False)[:, 0]
    ax = axes[0]
    step, metrics = report["step"], report["metrics"]
    ax.step(time, channels["x_setpoint"], where="post", label="X commanded", color="#4b5563", linestyle="--")
    ax.plot(time, channels["x_position"], ".-", label="X measured", color="#0072b2")
    target, band = step["target_reference"], metrics["settling_band"]
    ax.fill_between([step["time_s"], time[-1]], target - band, target + band,
                    color="#009e73", alpha=0.18, label=f"Settling band +/-{band:g}")
    ax.hlines(target, step["time_s"], time[-1], color="#009e73", linestyle=":", label="Target")
    ax.set_ylabel(f"X position [{report['position_unit']}]")
    ax.set_title(f"X response — {metrics['settling_status'].replace('_', ' ')}")
    cursor = 1
    if has_y:
        ax = axes[cursor]
        cursor += 1
        if "y_setpoint" in channels:
            ax.step(time, channels["y_setpoint"], where="post", label="Y commanded", color="#4b5563", linestyle="--")
        if "y_position" in channels:
            ax.plot(time, channels["y_position"], ".-", label="Y measured", color="#cc79a7")
        unit = trial.metadata.get("y_position_unit") or trial.metadata.get("position_unit") or "unknown"
        ax.set_ylabel(f"Y position [{unit}]")
        ax.set_title("Y disturbance during X trial")
    if has_servo:
        ax = axes[cursor]
        for name, label, color in (("x_servo_v", "X servo", "#d55e00"), ("y_servo_v", "Y servo", "#0072b2")):
            if name in channels:
                ax.plot(time, channels[name], ".-", label=label, color=color)
        ax.set_ylabel("Angle command [V]")
        ax.set_title("Servo commands — voltage requests angle")
    for ax in axes:
        ax.axvline(step["time_s"], color="#777777", linestyle=":", label="Step event")
        ax.grid(alpha=0.25)
        ax.legend(loc="best", fontsize=8, ncols=3)
    axes[-1].set_xlabel("Recorded elapsed time [s]")
    source = report["source"].upper()
    caption = "SYNTHETIC — no hardware measurements" if source == "SYNTHETIC" else f"Data source: {source} (metadata)"
    fig.suptitle(f"BNP AutoTune | {report['trial_id']}\n{caption}", fontsize=13)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160)
    fig.clear()
    return path
