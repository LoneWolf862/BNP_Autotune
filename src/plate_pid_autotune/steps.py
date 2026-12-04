"""Identify one commanded X step between two stable reference plateaus."""
from __future__ import annotations

import numpy as np

from .models import Step, Trial


def detect_step(trial: Trial, tolerance: float = 1e-9) -> Step:
    if not np.isfinite(tolerance) or tolerance < 0:
        raise ValueError("Reference tolerance must be finite and nonnegative")
    reference = trial.channels["x_setpoint"]
    changes = np.flatnonzero(np.abs(reference - reference[0]) > tolerance)
    if not len(changes):
        raise ValueError("No nonzero X setpoint step detected")
    index = int(changes[0])
    if index < 2 or len(reference) - index < 2:
        raise ValueError("Need at least two pre-step and two post-step samples")
    initial = float(np.median(reference[:index]))
    target = float(np.median(reference[index:]))
    if (np.ptp(reference[:index]) > tolerance or np.ptp(reference[index:]) > tolerance):
        raise ValueError("Expected one step between stable reference plateaus; split multiple steps or ramps")
    if abs(target - initial) <= 2 * tolerance:
        raise ValueError("Step amplitude is too small for the reference tolerance")
    return Step(index, float(trial.channels["time_s"][index]), initial, target, target - initial)
