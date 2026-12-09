# BNP AutoTune

Python tools to measure and tune a two-axis ball-and-plate rig controlled by an Allen-Bradley CompactLogix 5380 with 5069-IF8 and 5069-OF4 modules. Each position loop requests a servo angle through command voltage. The V0.2 export shows proportional, integral and filtered derivative paths on both axes. The first experiment steps X with the existing gains, holds the Y reference fixed and records both coordinates.

## Start at the rig

For the V0.2 project, use the [supervised pattern tuner](docs/PATTERN_TUNING.md) to record the existing Auto pattern, score its X-only leg and compare bounded one-gain candidates. Baseline recording works with the exported PLC logic. Applying a gain proposal requires the local approval and operating limits described in the guide.

1. Follow the [Ethernet and tag commissioning guide](docs/COMMISSIONING.md) to connect this PC, read tags with `bnp-plc probe` and capture an operator-commanded step with `bnp-plc record`. Python uses the free pycomm3 driver. Studio 5000 stays on the school workstation.
2. Implement the [one-step interface](docs/PLC_TRIAL.md) on the school workstation for PLC-timed acquisition. The PC commands `status`, `step` and `fetch` support a locally armed trial, optional X gain and filter changes, and a frozen two-axis recording. Hardware commissioning is pending.
3. Analyze a dedicated single-step recording with `bnp-autotune` as below. Use `bnp-autotune pattern laps CAPTURE` for the full SW_6 lap and the under-20-second goal, `pattern score` for the X leg, and `pattern next` for supervised one-parameter proposals.

The SW_6 pattern has five target locations and a three-second dwell at each. The minimum total dwell time is 15 seconds. The lap timer measures all five legs between equivalent reference edges in continuous Auto operation. The gain search isolates one X leg. Confirm the event's official start and finish for a timed run from rest.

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

- [Studio 5000 routine whiteboard](docs/controller/diagram.html)
- [Controller evidence and open hardware questions](docs/PLC_INTEGRATION.md).
- [Architecture and source-file responsibilities](docs/ARCHITECTURE.md).
- [CSV, metadata, metric definitions, export contract](docs/DATA_FORMAT.md).
- [Executed tests and synthetic example results](docs/VALIDATION.md).
- [Requirements](docs/REQUIREMENTS.md), [roadmap](docs/ROADMAP.md), [experiment safety](docs/EXPERIMENT_SAFETY.md), [agent instructions](AGENTS.md).

The [reviewed controller screenshots](docs/PLC_INTEGRATION.md) establish `position - reference` at both SUB blocks and derivative paths driven by filtered error. Overall feedback polarity, SSUM settings/X bias, filter parameters, calibration, timing and limits need verification on the running project.

## CSE 310 and later research

The supervised pattern search compares repeated legs at one X parameter setting at a time. Full-pattern optimization and hardware validation of gain changes remain open.

Repository: `LoneWolf862/BNP_Autotune`. The existing Python package/import name `plate_pid_autotune` is retained for compatibility. No license has been selected.
