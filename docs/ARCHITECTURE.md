# BNP AutoTune — Architecture

## Physical system and evidence

One ball moves on a plate with separate X/Y position-feedback controllers. Reviewed screenshots show PD paths with a filter before and after each derivative block. Both SUB blocks form position minus reference; both derivative inputs come from that error. Servo voltage requests angle. See the [controller review and signal-flow diagram](PLC_INTEGRATION.md) for exact visible connections, gains, Y offset and enable/limit paths. Overall feedback polarity, hidden block settings and hardware calibration remain unverified. Initial work analyzes X while Y remains at a fixed baseline.

```text
PLC: X/Y position feedback -> existing PD logic -> angle-command voltage -> plate
                                      |
                             completed trial recording
                                      |
                       CSV + companion trial metadata
                                      |
                 io.py -> Trial -> steps.py -> metrics.py
                                      |
                         export.py + plots.py
                                      |
                         JSON / CSV / PNG via cli.py
```

The PC communicates over EtherNet/IP to a named CompactLogix 5380. During commissioning it can observe existing tags with a PC clock. In a supervised trial the periodic PLC task timestamps both axes and publishes frozen buffers. The analyzer uses the clock identified in each recording.

## Implemented modules

| File | Responsibility |
|---|---|
| `plc_cli.py` | Optional pycomm3 connection, read-only tag probe and trial commands |
| `plc_record.py` | PC-timed read-only commissioning capture with per-read timing windows |
| `plc_trial.py` | Single-request trial handshake, frozen-buffer download and raw-file publication |
| `models.py` | Trial, step, and validated analysis configuration records |
| `io.py` | CSV/JSON loading, finite numbers, timestamps, optional-channel completeness, source and input hashes |
| `steps.py` | One commanded step between two stable reference plateaus; reject ramps/multiple steps |
| `metrics.py` | Direction-aware response metrics, time-weighted windows, effort, Y disturbance, quality flags |
| `plots.py` | Headless Matplotlib engineering plots; no signal modification |
| `export.py` | Version 1.0 JSON and stable flattened metric columns in CSV; raw-path overwrite protection |
| `cli.py` | Argument handling, orchestration, terminal summary, report output |
| `__main__.py` | Module entry point and compatibility with original starter imports |
| `plate_pid_autotune.py` | Existing source-checkout entry point |

NumPy handles arrays and interpolation; Matplotlib handles plots. Parsing uses the standard library. There is no need for pandas, SciPy, an ML framework, or a hardware SDK in Phase 1. Plotting imports are deferred until requested, and use the Agg canvas without a desktop GUI.

## Data flow and error handling

Raw CSV/JSON are read-only inputs; loaded channel arrays are read-only. The analyzer creates derived results containing input SHA-256 hashes, the reported source, metadata, analyzer/schema versions, configuration and flags. Defaults are analysis conventions, not inferred hardware parameters.

Required missing/non-finite measurements and invalid timestamps reject the trial. Absent optional columns are permitted. An optional column with any blank cells is excluded as a whole and flagged, while malformed/non-finite optional numeric values reject the input. No sample rows are dropped, sorted, imputed, smoothed, or resampled. The final averaging-window boundary and rise crossings use documented interpolation.

Irregular sampling remains usable with actual time intervals. Large gaps flag uncertainty and reset a potential settling observation. A finite trace can only support settling **within the recorded interval**, not stability for all future time.

The final-window error is always an estimate; non-settled windows are explicitly flagged. Missing metrics are null, not zero or an artificial penalty. Comparing different trial durations, step magnitudes, starting errors or voltage baselines needs an explicit later comparison policy.

Settling comparisons allow only relative floating-point roundoff, so changing position units does not introduce an absolute band expansion. Unrepresentable time windows and overflowing calculations produce validation errors before output. Output paths are checked against both raw inputs and one another to prevent aliased JSON/CSV/PNG files from overwriting each other.

## Extension boundaries

Phase 2: `analysis.py` for filtering/sorting/aggregation of repeated trials, two engineering questions, and reproducible comparison tables. Keep raw and any future filtered signals distinct, document filter delay, and never silently use smoothing to improve reported performance.

Use repeated measurements to define scoring and bounded candidate recommendations. The [trial interface](PLC_TRIAL.md) defines PLC ownership of execution and permits for each trial. A future optimizer can propose parameters after verification of timing, bounds and fault behavior on the rig.
