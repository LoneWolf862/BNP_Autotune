# BNP AutoTune

**Phase 1: offline step-response analyzer.** Python research software for a two-axis, single-ball **ball-and-plate** apparatus. The supplied X/Y screenshots show **PD paths with filtering**, with no integral term visible in the captured regions. The long-term objective remains full PID tuning.

Each position-feedback controller requests a servo **angle through command voltage**. Initial experiments tune X while keeping Y at a documented stable baseline and measuring Y disturbance. Python analyzes completed recordings; no PLC communication, gain writing, direct servo control, optimizer, or unattended experiments are implemented.

## Run the analyzer

Requires Python 3.11+ with NumPy and Matplotlib. In PowerShell, from this repository:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe plate_pid_autotune.py data/examples/synthetic_x_step.csv
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

After installation, `bnp-autotune TRIAL.csv` or `python -m plate_pid_autotune TRIAL.csv` provides the same CLI. The original checkout entry point is retained.

```powershell
.\.venv\Scripts\python.exe plate_pid_autotune.py data/examples/synthetic_positive.csv --output-dir reports/positive
.\.venv\Scripts\python.exe plate_pid_autotune.py data/examples/synthetic_negative.csv --output-dir reports/negative
.\.venv\Scripts\python.exe plate_pid_autotune.py data/examples/synthetic_nonsettling.csv --output-dir reports/nonsettling
```

Each run writes `metrics.json`, `metrics.csv`, and `response.png`. Use `--no-plot` for metrics only, `--metadata PATH.json` to select a companion file, and `--help` for analysis tolerances and windows. By default metadata comes from the same-stem JSON and outputs go to `reports/<CSV stem>/`. Derived reports can be regenerated; raw input paths are protected from overwrite.

## Implemented analysis

- Strict CSV and metadata validation; clear errors for invalid numbers, duplicate/non-monotonic timestamps, malformed rows, missing required measurements, or ambiguous steps.
- One positive or negative commanded X step between stable reference plateaus.
- Interpolated 10–90% rise time, overshoot and inverse-response undershoot, settling status/time, final-window signed/absolute error, and IAE.
- Baseline-relative servo effort in V²·s and RMS volts when commands are recorded; saturation flags only when limits are supplied.
- Y baseline motion and reference tracking error where measurements permit.
- X response, Y disturbance, and servo command plots on actual recorded timestamps.
- Versioned JSON and stable CSV metric columns, including provenance, analysis settings, input hashes, and quality flags.

Missing optional channels do not prevent X analysis. Missing metadata remains **unknown**, never implicitly experimental or synthetic. Non-settling and insufficiently observed responses have null settling times. Measurement noise is not smoothed away; gaps are flagged and can invalidate a claimed continuous settling hold.

## Synthetic examples

All checked-in datasets are **synthetic**. They do not demonstrate hardware performance or suggest gains. The original tiny fixture is preserved. Reproduce the longer positive, negative, and non-settling examples with:

```powershell
python scripts/generate_synthetic_examples.py
```

These are analytic illustrative curves, not a calibrated model of the plate or a PD controller simulation. Invented example voltages and sampling periods are not apparatus settings.

![Synthetic positive X step](docs/examples/positive/response.png)

[Negative-step plot](docs/examples/negative/response.png) · [Non-settling plot](docs/examples/nonsettling/response.png) · [Example JSON](docs/examples/positive/metrics.json)

## Documentation

- [Controller evidence and open hardware questions](docs/PLC_INTEGRATION.md).
- [Architecture and source-file responsibilities](docs/ARCHITECTURE.md).
- [CSV, metadata, metric definitions, export contract](docs/DATA_FORMAT.md).
- [Executed tests and synthetic example results](docs/VALIDATION.md).
- [Requirements](docs/REQUIREMENTS.md), [roadmap](docs/ROADMAP.md), [experiment safety](docs/EXPERIMENT_SAFETY.md), [agent instructions](AGENTS.md).

The [reviewed controller screenshots](docs/PLC_INTEGRATION.md) establish `position - reference` at both SUB blocks and derivative paths driven by filtered error. Displayed gains are X Kp/Kd = 0.155/0.06 and Y Kp/Kd = 0.1/0.04; Y_Offset = 3.26 feeds SSUM.In4. Overall feedback polarity, SSUM settings/X bias, filters, calibration, timing, limits and exact PLC identity remain unresolved. These observations are not gain recommendations or hardware test results.

## CSE 310 and later research

Phase 2 will add repeated-trial filtering, sorting, aggregation, and answers to engineering questions. Phase 1 exports retain the metadata and quantitative results needed for that work. Signal smoothing, ranking/scoring, conventional gain search, Bayesian/Gaussian-process optimization, and PLC integration are deferred. Verify the exact course rubric before final submission; this implementation alone does not establish full module compliance.

Repository: `LoneWolf862/BNP_Autotune`. The existing Python package/import name `plate_pid_autotune` is retained for compatibility. No license has been selected.
