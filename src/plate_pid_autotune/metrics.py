"""Deterministic engineering metrics over recorded samples, not a plant model."""
from __future__ import annotations

from dataclasses import asdict
import math

import numpy as np

from . import __version__
from .models import AnalysisConfig, Trial
from .steps import detect_step

ROUNDING_RTOL = 8 * np.finfo(float).eps


def integral(time: np.ndarray, values: np.ndarray) -> float:
    """Trapezoids on actual timestamps (compatible with NumPy 1.26 and 2.x)."""
    return float(np.sum(np.diff(time) * (values[:-1] + values[1:]) / 2))


def time_mean(time: np.ndarray, values: np.ndarray) -> float:
    if len(time) < 2 or time[-1] <= time[0]:
        raise ValueError("Averaging window must have a positive, representable duration")
    return integral(time, values) / float(time[-1] - time[0])


def _crossing(time: np.ndarray, progress: np.ndarray, level: float) -> float | None:
    # A threshold already exceeded at the first post-step observation is censored.
    if progress[0] >= level:
        return None
    hits = np.flatnonzero((progress[:-1] < level) & (progress[1:] >= level))
    if not len(hits):
        return None
    i = int(hits[0])
    fraction = (level - progress[i]) / (progress[i + 1] - progress[i])
    return float(time[i] + fraction * (time[i + 1] - time[i]))


def _effort(trial: Trial, axis: str, index: int, flags: list[str]) -> dict | None:
    channel = f"{axis}_servo_v"
    if channel not in trial.channels:
        return None
    time = trial.channels["time_s"]
    voltage = trial.channels[channel]
    baseline = trial.metadata.get(f"{axis}_servo_baseline_v")
    baseline_source = "metadata" if baseline is not None else "pre_step_time_mean"
    if baseline is None:
        baseline = time_mean(time[:index], voltage[:index])
    deviation = voltage[index:] - baseline
    duration = float(time[-1] - time[index])
    squared = integral(time[index:], deviation**2)
    limits = trial.metadata.get(f"{axis}_servo_limits_v")
    at_limit = None
    outside = None
    if limits is not None:
        low, high = limits
        at_limit = int(np.count_nonzero((voltage[index:] <= low) | (voltage[index:] >= high)))
        outside = int(np.count_nonzero((voltage[index:] < low) | (voltage[index:] > high)))
        if at_limit:
            flags.append(f"servo_at_or_beyond_limit:{axis}")
        if outside:
            flags.append(f"servo_outside_limits:{axis}")
    else:
        flags.append(f"servo_limits_unknown:{axis}")
    return {
        "baseline_v": float(baseline), "baseline_source": baseline_source,
        "integrated_squared_deviation_v2_s": squared,
        "rms_deviation_v": float(np.sqrt(squared / duration)),
        "peak_deviation_v": float(np.max(np.abs(deviation))),
        "limits_v": limits, "at_or_beyond_limit_samples": at_limit,
        "outside_limit_samples": outside,
    }


def _cross_axis(trial: Trial, index: int, flags: list[str]) -> dict | None:
    channels = trial.channels
    if "y_position" not in channels:
        return None
    time = channels["time_s"]
    position = channels["y_position"]
    before_t, after_t = time[:index], time[index:]
    baseline_position = time_mean(before_t, position[:index])
    movement = position[index:] - baseline_position
    result = {
        "position_unit": trial.metadata.get("y_position_unit") or trial.metadata.get("position_unit") or "unknown",
        "baseline_position": baseline_position,
        "peak_motion_from_baseline": float(np.max(np.abs(movement))),
        "rms_motion_from_baseline": float(np.sqrt(time_mean(after_t, movement**2))),
        "baseline_tracking_error": None, "pre_step_rms_tracking_error": None,
        "post_step_rms_tracking_error": None, "peak_abs_tracking_error": None,
        "peak_tracking_error_change": None, "reference_changed": None,
    }
    if "y_setpoint" not in channels:
        flags.append("y_reference_missing")
        return result
    error = position - channels["y_setpoint"]
    baseline_error = time_mean(before_t, error[:index])
    changed = bool(np.ptp(channels["y_setpoint"]) > 1e-9)
    if changed:
        flags.append("y_reference_changed_coupling_confounded")
    result.update(
        baseline_tracking_error=baseline_error,
        pre_step_rms_tracking_error=float(np.sqrt(time_mean(before_t, error[:index]**2))),
        post_step_rms_tracking_error=float(np.sqrt(time_mean(after_t, error[index:]**2))),
        peak_abs_tracking_error=float(np.max(np.abs(error[index:]))),
        peak_tracking_error_change=float(np.max(np.abs(error[index:] - baseline_error))),
        reference_changed=changed,
    )
    return result


def _check_finite_result(value: object) -> None:
    if isinstance(value, dict):
        for item in value.values():
            _check_finite_result(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _check_finite_result(item)
    elif isinstance(value, float) and not math.isfinite(value):
        raise ValueError("Analysis exceeds the finite numeric range; rescale the input units")


def analyze_trial(trial: Trial, config: AnalysisConfig | None = None) -> dict:
    """Return finite metrics, or a validation error before any reports are written."""
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            result = _analyze_trial(trial, config)
    except (FloatingPointError, OverflowError) as exc:
        raise ValueError("Analysis exceeds the finite numeric range; rescale the input units") from exc
    _check_finite_result(result)
    return result


def _analyze_trial(trial: Trial, config: AnalysisConfig | None) -> dict:
    config = config or AnalysisConfig()
    step = detect_step(trial, config.reference_tolerance)
    channels = trial.channels
    time, position = channels["time_s"], channels["x_position"]
    i = step.index
    post_t, post_x = time[i:], position[i:]
    duration = float(post_t[-1] - post_t[0])
    flags = list(trial.quality_flags)
    dt = np.diff(time)
    median_dt = float(np.median(dt))
    nominal = trial.metadata.get("nominal_sample_period_s")
    cadence = nominal if nominal is not None else median_dt
    gap_indices = np.flatnonzero(dt > config.gap_factor * cadence)
    if not np.allclose(dt, median_dt, rtol=0.05, atol=1e-12):
        flags.append("irregular_sampling")
    if nominal is not None and not np.allclose(dt, nominal, rtol=0.05, atol=1e-12):
        flags.append("nominal_sample_period_mismatch")
    if len(gap_indices):
        flags.append("sampling_gaps_metrics_are_estimates")
    declared_step = trial.metadata.get("step_start_s")
    if declared_step is not None and not np.isclose(declared_step, step.time_s, rtol=0, atol=1e-9):
        flags.append("metadata_step_time_mismatch")
    declared_magnitude = trial.metadata.get("step_magnitude")
    if declared_magnitude is not None and not np.isclose(
        declared_magnitude, step.amplitude, rtol=0, atol=config.reference_tolerance
    ):
        flags.append("metadata_step_magnitude_mismatch")
    band = max(config.settling_absolute, config.settling_fraction * abs(step.amplitude))
    if not math.isfinite(band) or band <= 0:
        raise ValueError("Settling band is outside the numeric range; rescale the input units")
    initial_position = time_mean(time[:i], position[:i])
    initial_error = step.initial_reference - initial_position
    if abs(initial_error) > band:
        flags.append("initial_position_off_reference")
    if np.ptp(position[:i]) > 2 * band:
        flags.append("pre_step_position_not_stable")

    measured_change = step.target_reference - initial_position
    t10 = t90 = rise = None
    if measured_change == 0 or np.sign(measured_change) != np.sign(step.amplitude):
        flags.append("rise_unavailable_initial_position_beyond_target")
    else:
        progress = (post_x - initial_position) / measured_change
        t10 = _crossing(post_t, progress, 0.1)
        t90 = _crossing(post_t, progress, 0.9)
        if progress[0] >= 0.1:
            flags.append("rise_left_censored")
        elif t10 is None or t90 is None:
            flags.append("rise_threshold_not_reached")
        elif t90 >= t10:
            rise = t90 - t10

    direction = float(np.sign(step.amplitude))
    overshoot = max(0.0, float(np.max(direction * (post_x - step.target_reference))))
    # Inverse response relative to the initial reference, NOT ordinary target error.
    undershoot = max(0.0, float(np.max(-direction * (post_x - step.initial_reference))))
    distance = np.abs(post_x - step.target_reference)
    # Only permit relative floating-point roundoff at the boundary; an absolute
    # epsilon would silently widen the physical band when position units shrink.
    outside = np.flatnonzero((distance > band) & ~np.isclose(distance, band, rtol=ROUNDING_RTOL, atol=0))
    settled_start = int(outside[-1]) + 1 if len(outside) else 0
    # Do not claim an uninterrupted settled interval across a missing-sample gap.
    trailing_gaps = [int(g) - i + 1 for g in gap_indices if int(g) >= i + settled_start]
    if trailing_gaps:
        settled_start = trailing_gaps[-1]
        flags.append("settling_observation_restarted_after_gap")
    settling_time = None
    if settled_start >= len(post_t):
        settling_status = "not_settled"
        observed_hold = 0.0
    else:
        observed_hold = float(post_t[-1] - post_t[settled_start])
        hold_too_short = observed_hold < config.minimum_settled_duration_s and not np.isclose(
            observed_hold, config.minimum_settled_duration_s, rtol=ROUNDING_RTOL, atol=0
        )
        if len(post_t) - settled_start < 2 or hold_too_short:
            settling_status = "insufficient_observation"
        else:
            settling_status = "settled_within_record"
            settling_time = float(post_t[settled_start] - step.time_s)
    if settling_time is None:
        flags.append(settling_status)

    requested_window = config.steady_state_window_s or duration * 0.2
    if requested_window > duration:
        flags.append("steady_state_window_truncated")
    tail_start = float(max(step.time_s, post_t[-1] - requested_window))
    if tail_start >= post_t[-1]:
        raise ValueError("Steady-state window is too short to be representable at the recorded timestamps")
    error = channels["x_setpoint"][i:] - post_x
    # Include an interpolated boundary so a time window does not become sample-count weighted.
    tail_t = np.concatenate(([tail_start], post_t[post_t > tail_start]))
    tail_error = np.interp(tail_t, post_t, error)
    final_error = time_mean(tail_t, tail_error)
    if settling_time is None or tail_start < step.time_s + settling_time:
        flags.append("steady_state_estimate_not_entirely_settled")

    metrics = {
        "initial_position": initial_position, "initial_error": initial_error,
        "rise_time_s": rise,
        "rise_10_time_s": t10, "rise_90_time_s": t90,
        "overshoot": overshoot, "overshoot_percent": 100 * (overshoot / abs(step.amplitude)),
        "undershoot": undershoot, "undershoot_percent": 100 * (undershoot / abs(step.amplitude)),
        "settling_time_s": settling_time, "settling_status": settling_status,
        "settling_band": band, "observed_settled_duration_s": observed_hold,
        "steady_state_error": final_error,
        "steady_state_absolute_error": time_mean(tail_t, np.abs(tail_error)),
        "steady_state_window_start_s": tail_start,
        "steady_state_window_end_s": float(time[-1]),
        "iae": integral(post_t, np.abs(error)),
        "final_position": float(position[-1]), "final_sample_error": float(error[-1]),
        "control_effort_x": _effort(trial, "x", i, flags),
        "control_effort_y": _effort(trial, "y", i, flags),
        "cross_axis_y": _cross_axis(trial, i, flags),
    }
    unit = trial.metadata.get("x_position_unit") or trial.metadata.get("position_unit") or "unknown"
    return {
        "schema_version": "1.0", "analyzer_version": __version__,
        "trial_id": trial.metadata.get("trial_id") or (trial.input_paths[0].stem if trial.input_paths else "unnamed"),
        "source": trial.metadata.get("source", "unknown"), "active_axis": "x",
        "position_unit": unit, "iae_unit": f"{unit}*s",
        "metadata": dict(trial.metadata),
        "inputs": [{"name": p.name, "sha256": digest} for p, digest in zip(trial.input_paths, trial.input_sha256)],
        "config": asdict(config), "step": asdict(step),
        "sampling": {"samples": len(time), "median_period_s": median_dt,
                     "min_period_s": float(np.min(dt)), "max_period_s": float(np.max(dt)),
                     "gap_count": len(gap_indices), "post_step_duration_s": duration},
        "metrics": metrics, "quality_flags": list(dict.fromkeys(flags)),
    }
