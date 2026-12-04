# Phase 1 Validation — 2026-12-04

Validation performed on Windows with Python 3.12.3, NumPy 2.5.5 and Matplotlib 3.11.2 in the repository-local `.venv`. These are the versions exercised, not a hardware/software compatibility certification for all supported Python versions.

## Automated tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

**Result: 40 tests passed.** Includes both original starter smoke tests and 38 analyzer tests for input/metadata validation, positive/negative/nonunit steps, interpolated rise, initial error, overshoot/undershoot, settling duration and gaps, signed/time-weighted error, IAE, baseline-relative effort, optional channels, Y disturbance, source identification, stable CSV columns, JSON nulls, CLI errors, plots and input overwrite protection (including hard links).

`python -m pip check` in the virtual environment reported no broken requirements. No hardware tests were performed. An initial run before installing Matplotlib could not execute plotting tests; the complete installed-environment run above passed.

## End-to-end synthetic examples

```powershell
.\.venv\Scripts\python.exe plate_pid_autotune.py data/examples/synthetic_positive.csv --output-dir docs/examples/positive
.\.venv\Scripts\python.exe -m plate_pid_autotune data/examples/synthetic_negative.csv --output-dir docs/examples/negative
.\.venv\Scripts\bnp-autotune.exe data/examples/synthetic_nonsettling.csv --output-dir docs/examples/nonsettling
```

All three entry points completed and generated JSON, CSV and PNG. The three plots were visually inspected for units, source labeling, reference/measurement traces, event/target/band and optional Y/servo panels. Matplotlib used a temporary cache because the execution sandbox denied its default user cache path; rendering succeeded.

| Analytic fixture | Step [cm] | Rise [s] | Overshoot [%] | Settling [s] | IAE [cm·s] |
|---|---:|---:|---:|---:|---:|
| Synthetic positive | +1 | 0.437180 | 12.623247 | 1.500000 | 0.413470 |
| Synthetic negative | -1 | 0.437180 | 12.623247 | 1.500000 | 0.413470 |
| Synthetic non-settling | +1 | 0.256564 | 99.996083 | null: not settled | 4.432889 |

These values describe invented analytic curves only. They are not measured plate performance, a calibrated plant simulation, or evidence for any PD gain choice. Servo limits are unknown even in these examples and are flagged as such.

The original `synthetic_x_step.csv` and its JSON companion have no changes relative to the initial repository commit. Input hashes are included in each report; `.gitattributes` preserves fixture bytes across checkouts.

## Remaining validation

Review actual screenshots/full PLC logic, verified units, timing, voltage calibration, limits, and a real offline recording before interpreting results as hardware performance. Repeated-trial filtering/sorting/aggregation, the two engineering questions and exact CSE 310 rubric mapping remain later work. PLC communication and ML optimization are outside Phase 1.
