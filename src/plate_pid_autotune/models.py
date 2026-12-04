"""Data structures shared by the offline analyzer; no hardware dependencies."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

import numpy as np


@dataclass(frozen=True)
class Trial:
    channels: Mapping[str, np.ndarray]
    metadata: Mapping[str, Any]
    quality_flags: tuple[str, ...] = ()
    input_paths: tuple[Path, ...] = ()
    input_sha256: tuple[str, ...] = ()


@dataclass(frozen=True)
class AnalysisConfig:
    # Analysis choices, NOT sensor calibration or PLC settings.
    reference_tolerance: float = 1e-9
    settling_fraction: float = 0.02
    settling_absolute: float = 0.0
    minimum_settled_duration_s: float = 0.2
    steady_state_window_s: float | None = None
    gap_factor: float = 1.5

    def __post_init__(self) -> None:
        for name in ("reference_tolerance", "settling_fraction", "settling_absolute",
                     "minimum_settled_duration_s", "gap_factor"):
            value = getattr(self, name)
            if not np.isfinite(value) or value < 0:
                raise ValueError(f"{name} must be finite and nonnegative")
        if self.minimum_settled_duration_s <= 0:
            raise ValueError("minimum_settled_duration_s must be positive")
        if self.settling_fraction == 0 and self.settling_absolute == 0:
            raise ValueError("A positive settling tolerance is required")
        if self.gap_factor <= 1:
            raise ValueError("gap_factor must exceed 1")
        if self.steady_state_window_s is not None and (
            not np.isfinite(self.steady_state_window_s) or self.steady_state_window_s <= 0
        ):
            raise ValueError("steady_state_window_s must be finite and positive")


@dataclass(frozen=True)
class Step:
    index: int
    time_s: float
    initial_reference: float
    target_reference: float
    amplitude: float
