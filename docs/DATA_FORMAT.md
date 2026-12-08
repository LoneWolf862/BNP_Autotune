# BNP AutoTune — Offline Data and Result Contract

Export schema 1.0, analyzer 0.2.0. The analyzer accepts the same CSV fields for both acquisition methods. Files under `data/examples/` are synthetic. Physical channel mappings and calibration require verification against the running project. [Candidate symbolic tag mappings](PLC_INTEGRATION.md#candidate-offline-channel-mapping)

`bnp-plc record` adds `read_start_s` and `read_end_s` and labels host polling in metadata. The analyzer flags PC-timed observations. The frozen PLC buffer uses elapsed controller microseconds converted to seconds and records the applied controller settings. Both acquisition paths carry the outcome in JSON. The analyzer flags aborted or interrupted trials for exclusion from performance comparisons when the surviving samples are sufficient to analyze a step.

## CSV input

| Column | Required | Meaning / units |
|---|---|---|
| `time_s` | Yes | Nonnegative elapsed seconds, strictly increasing |
| `x_setpoint` | Yes | Commanded X ball position |
| `x_position` | Yes | Measured X ball position, same units as X reference |
| `y_setpoint` | No | Commanded Y ball position |
| `y_position` | No | Measured Y ball position, same units as Y reference |
| `x_servo_v` | No | X servo angle-command voltage [V] |
| `y_servo_v` | No | Y servo angle-command voltage [V] |

UTF-8 (optional BOM), header row, comma-separated numeric fields. Extra columns are ignored; duplicate headers and inconsistent row lengths are errors. Required numeric values must be finite and present. Duplicate, decreasing, negative or non-finite timestamps are errors; the program does not sort input rows.

Optional columns may be absent. Any blank cell in an optional column excludes that entire channel and adds `incomplete_optional_channel:<name>`; other metrics remain available. Non-numeric/non-finite values in any recognized channel are errors. Blank physical lines are ignored by the CSV reader; missing observations must be evident from timestamps or empty cells.

At least two samples before and two at/after one X step are required. The first observed departure from the initial reference marks the event; all pre/post reference samples must each form a stable plateau within `reference_tolerance` (default 1e-9 position units). Plateau medians define initial/target reference. Amplitude must exceed twice the tolerance. Ramps, multiple steps, and trials starting after the step are rejected. Split multi-event recordings into separate documented derived trials while preserving the raw archive.

## Companion metadata

Automatically read `trial.json` beside `trial.csv`, or specify `--metadata`. Omitted metadata permits analysis with source/units explicitly unknown. An explicitly requested missing file is an error.

```json
{
  "trial_id": "experiment-identifier",
  "source": "unknown",
  "active_axis": "x",
  "position_unit": null,
  "position_sign_convention": null,
  "nominal_sample_period_s": null,
  "kp_x": null,
  "kd_x": null,
  "ki_x": null,
  "kp_y": null,
  "kd_y": null,
  "ki_y": null,
  "controller_revision": "TBD",
  "step_start_s": null,
  "step_magnitude": null,
  "x_servo_baseline_v": null,
  "y_servo_baseline_v": null,
  "x_servo_limits_v": null,
  "y_servo_limits_v": null,
  "notes": "Unknown values are null, not fabricated."
}
```

- `source`: `synthetic`, `experimental`, or `unknown`. This records the provider's declaration, not independent validation. Names alone do not establish provenance.
- `active_axis`: X only in Phase 1. Y stays at a fixed baseline during intended experiments.
- `position_unit`: a shared physical unit; `x_position_unit` and `y_position_unit` override it per axis. Unknown units are labeled unknown; no conversion or dimensional calibration is inferred.
- Numeric gains, cadence, step information, baselines and limits may be omitted/null. Known cadence must be positive; limits must be a finite `[lower, upper]` pair. Gain sign conventions are not invented or constrained by the analyzer.
- Step time/magnitude metadata is checked against detected CSV values and discrepancies are flagged; it does not override the data.
- Baseline voltage is an analysis reference, not necessarily neutral. Limits are supplied diagnostic values, not PLC safety enforcement.
- Extra metadata (operator, date, revision, abort/intervention notes, filter settings) is preserved in exports. Phase 1 does not interpret free-text abort notes as validated safety status.

## Metric definitions

All metrics use raw samples. Let `t0` be the first post-step timestamp, `r0` and `r1` the reference plateau medians, `A = r1-r0`, and `s = sign(A)`. Integration is the trapezoidal sum on **actual timestamps**. Post-step integrals run from `t0` to the final sample; the unobserved interval before `t0` is not guessed.

| Metric | Definition |
|---|---|
| Initial position/error | Time-weighted pre-step position `x0`; signed error `r0-x0`. Flag appreciable initial error and changing pre-step position. |
| Rise time [s] | `t90-t10` using progress `(x-x0)/(r1-x0)`, with linear interpolation at the first upward 10% and 90% crossings at/after `t0`. Threshold times are absolute recorded seconds. If the first post-step sample is already at/past 10%, the rise is left-censored (null), not assumed instantaneous. Missing thresholds or starting beyond the target also produce null with a reason. |
| Overshoot | `max(0, max(s*(x-r1)))`; percent is `100*overshoot/abs(A)`. |
| Undershoot | Inverse response beyond the **initial reference**, `max(0, max(-s*(x-r0)))`; percent uses `abs(A)`. This is not the normal initial distance to target or a secondary dip below the target. |
| Settling band | Half-width `max(settling_fraction*abs(A), settling_absolute)`; defaults 2% and 0 position units. This is a configurable analysis choice, not sensor accuracy. |
| Settling time [s] | First in-band **sample** after the last out-of-band sample, relative to `t0`, with every remaining sample in band. Require at least two samples and `minimum_settled_duration_s` (default 0.2 s) of observed hold. No between-sample settling interpolation. |
| Steady-state error | Time-weighted signed mean `reference-position` over the final 20% of post-step duration, or `--steady-state-window-s`. An interpolated start boundary makes the window time-based. Oversized requested windows are clipped/flagged. |
| Steady-state absolute error | Trapezoidal mean of absolute errors in that same final window; not the absolute signed mean. A window not entirely observed settled is flagged. |
| IAE | Trapezoidal sum of sample `abs(x_setpoint-x_position)`, in position-unit·s. |
| Servo effort | Integral `(u-u_baseline)^2 dt` in V²·s, RMS deviation [V], and peak absolute deviation [V]. Baseline is supplied metadata or the pre-step time mean; baseline source is exported. This is a command-activity proxy, **not electrical energy or motor velocity**. |
| Y disturbance | Peak/RMS `y_position-pre_step_mean(y_position)`. If Y reference exists, also baseline `y_position-y_setpoint`, pre/post RMS tracking error, peak absolute error, and peak change from baseline error. |

Y reference changes flag confounded coupling interpretation. Y position without a reference still supports baseline-motion metrics; tracking metrics are null. Either servo command can be analyzed independently.

Band/hold comparisons permit only relative floating-point roundoff (eight machine epsilons), not an absolute tolerance floor in physical units or seconds. A final averaging window too short to be represented at the recorded timestamps is rejected with a validation error; use a larger window. Calculations outside the finite numeric range are rejected before reports are written. Rescale the input units if needed, recording that conversion separately from immutable raw data.

`settling_status` is `settled_within_record`, `not_settled` (final sample outside), or `insufficient_observation` (in band but too little observed hold). The latter two have `settling_time_s: null`. No finite recording proves future stability. Noise may produce an early rise crossing; Phase 1 uses first crossings without filtering/debouncing, and requires review of the plotted trace.

## Sampling and quality flags

Intervals varying by more than 5% from the median flag irregular sampling. Known nominal cadence is checked with the same relative tolerance. A gap exceeds `gap_factor` (default 1.5) times the supplied nominal period or, when absent, the median. The reported median is descriptive, **not a verified PLC task period**. Uniformly missing samples cannot be detected without a known cadence.

Gaps flag integral/interpolation uncertainty and restart any candidate continuous settling hold after the last gap within it. Metrics still use trapezoids across the gap; they are estimates, not recovered measurements. Other flags cover unknown provenance/units/limits, incomplete optional channels, metadata disagreement, initial error, missing/censored rise, insufficient/non-settling response, unsettled final windows, changing Y reference and servo limits.

Servo saturation diagnostics count post-step samples at or beyond supplied limits and separately outside limits. Unknown limits yield null counts; flat voltages alone do not prove saturation. No safety-region or controller-stability certification is performed.

## Machine-readable outputs

- `metrics.json`: `schema_version`, `analyzer_version`, `trial_id`, `source`, `active_axis`, units, preserved `metadata`, input names/SHA-256 hashes, `config`, `step`, `sampling`, `metrics`, `quality_flags`.
- Missing optional metric groups or unavailable scalar metrics are JSON `null`; never NaN/Infinity or artificial zero.
- `metrics.csv`: one trial per file, fixed dotted metric/config/step/sampling columns. Optional group columns remain present and blank when unavailable. Metadata, input records, flags and limit arrays are JSON-encoded cells. Source and units are retained. These fields support later filtering, sorting and aggregation without introducing a scoring policy now.
- `response.png`: measured/reference X, event, target/band; Y and servo panels when available. Every plot labels the declared source and recorded units.
- CLI defaults to `reports/<CSV stem>/`; outputs may replace previous derived reports. CSV/metadata inputs are protected against direct, symlink and hard-link output collisions. Output files must also be distinct from one another, including filesystem aliases.

Breaking result-contract changes require a schema-version update. Compare trials only with compatible units, settings, durations, step definitions, and provenance.
