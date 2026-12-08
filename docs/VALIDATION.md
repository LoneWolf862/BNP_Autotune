# Validation

## CompactLogix commissioning client, 2026-12-08

Version 0.2.0 was installed on the dedicated Windows PC with Python 3.12.16 and pycomm3 1.2.14. All 63 unittest cases passed. The 14 commissioning tests use an in-memory endpoint, including scratch-tag write verification, a missing tag, PC read timing, interrupted capture, stale arm IDs, rejected requests, acknowledgement loss, inconsistent buffers and a frozen request-to-analyzer round trip. The installed analyzer also processed the synthetic positive step. The dependency check passed.

The PC was disconnected from the rig. The PLC program, live communication, analog channel mapping, timing and physical response still require commissioning.

## Phase 1 validation, 2026-12-04

Validation performed for analyzer 0.1.1 on Windows with Python 3.12.3, NumPy 2.5.5 and Matplotlib 3.11.2 in the repository-local `.venv`. These are the versions exercised, not a hardware/software compatibility certification for all supported Python versions.

## Automated tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

**Result: 49 tests passed.** Includes both original starter smoke tests and 47 analyzer tests for input/metadata validation, positive/negative/nonunit steps, interpolated rise, initial error, overshoot/undershoot, settling duration and gaps, signed/time-weighted error, IAE, baseline-relative effort, optional channels, Y disturbance, source identification, stable CSV columns, JSON nulls, CLI errors, plots and input/output collision protection (including hard links).

`python -m pip check` in the virtual environment reported no broken requirements. No hardware tests were performed. An initial run before installing Matplotlib could not execute plotting tests; the complete installed-environment run above passed.

## PR correctness review and regression fixes

The original 40 tests passed at review start. Additional counterexamples exposed these issues in 0.1.0; regression tests were run before and after the fixes:

- An absolute 1e-12 allowance could dwarf a small settling band: a response with 20% residual error at step magnitude 1e-13 was falsely labeled settled. The analogous time allowance could accept an observed hold shorter than requested. Comparisons now permit relative machine roundoff only; ordinary floating-point band boundaries still work.
- Multiplying the response displacement by the step amplitude to compare signs underflowed for tiny valid steps and incorrectly removed rise time. Direction is now compared without multiplying magnitudes, for positive and negative steps.
- A positive final-window duration could round to zero at the recorded timestamps and raise `ZeroDivisionError`. It now produces an actionable validation error before output.
- Finite input values could overflow derived metrics, and oversized JSON gain integers raised `OverflowError`. Both now produce validation errors instead of non-finite results or tracebacks.
- Hard-linked JSON/CSV destinations could overwrite each other. All report destinations are now checked for alias collisions before any write, as well as for collisions with raw inputs.

The result schema remains 1.0; analyzer version 0.1.1 identifies the corrections. The normal synthetic example results below are unchanged at the displayed precision.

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

The supplied X/Y screenshots have now been reviewed and retained unchanged under `docs/controller/`; see [the controller review](PLC_INTEGRATION.md). SUB input order, filtered-error derivative paths, displayed gains, the Y offset and visible enable/limit paths are documented. Obtain the full logic/block properties, verified units, timing, voltage calibration, limits and a real offline recording before interpreting results as hardware performance. Repeated-trial filtering/sorting/aggregation, the two engineering questions and exact CSE 310 rubric mapping remain later work. PLC communication and ML optimization are outside Phase 1.
