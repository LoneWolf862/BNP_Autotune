# Data Contract and Metric Definitions (Provisional)

This is a **proposed** offline data contract; revise once actual PLC tags/sample capture are known. Do **not** represent synthetic example data as hardware measurements.

## Per-sample CSV

| Column | Meaning | Unit |
|---|---|---|
| `time_s` | monotonic elapsed time after recording start | seconds |
| `x_setpoint` | commanded ball X position | TBD physical unit; metadata must specify |
| `x_position` | observed ball X position | same as X setpoint |
| `y_setpoint` | commanded ball Y position | TBD physical unit |
| `y_position` | observed ball Y position | same as Y setpoint |
| `x_servo_v` | servo position-request command | volts |
| `y_servo_v` | servo position-request command | volts |

**Required:** time and X setpoint/position for the initial analysis. Y and servo channels are highly recommended and required for coupling/effort metrics. The example CSV includes all seven columns. Record calibration and scaling separately; do not silently mix inches, centimeters, degrees and volts.

## Suggested companion metadata (`trial.json` or trial manifest)

```json
{
  "trial_id": "synthetic-example-001",
  "source": "synthetic",
  "active_axis": "x",
  "position_unit": "cm",
  "nominal_sample_period_s": 0.1,
  "kp_x": null,
  "ki_x": null,
  "kd_x": null,
  "kp_y": null,
  "ki_y": null,
  "kd_y": null,
  "controller_revision": "TBD",
  "step_start_s": 0.2,
  "notes": "Illustration only; not a PLC measurement"
}
```

Unknown values must be `null` or marked TBD, **not invented numbers**.

## Metric conventions (initial proposal)

- **Step amplitude** `Δr = target_reference − initial_reference`; verify nonzero and compute from stable windows rather than one noisy sample. Support positive **and negative** steps.
- **Rise time** for a step starting at `t0`: elapsed time between first reliable 10% and 90% progress crossings relative to initial ball position and target change. Report separately if the initial measured position differs appreciably from the initial reference.
- **Overshoot**: maximum position excursion *past* the target in the step direction, expressed as a percentage of `abs(Δr)`; also consider absolute units. Negative-direction steps use sign-normalized error.
- **Settling time**: earliest time after which **every remaining sample** stays within a documented band (e.g., ±2% of step magnitude or an absolute minimum sensor tolerance). If the recording ends prematurely or the response leaves the band later, report not settled. Finite duration alone cannot prove infinite-horizon stability.
- **Steady-state error**: mean reference minus measured position over a documented final-time window; distinguish signed and absolute error.
- **IAE**: integrate `abs(setpoint - position)` over the post-step period using actual sample intervals (trapezoids).
- **Control effort**: use a defined signal such as integral of squared deviation of servo command from center/neutral (not simply raw volts, which has bias). Specify baseline and units.
- **Cross-axis disturbance**: absolute or RMS `y_position − y_setpoint` during X trials, compared to pre-step baseline.

## Quality flags

Examples: missing data, time not monotonic, insufficient pre/post samples, saturated voltage, ball outside safe region, intervention, trial timeout, no settled period. Flag these distinctly; do not include failed trials in rank scores without an explicit penalty policy.

## Test dataset policy

The checked-in example is **synthetic and tiny**, designed to exercise input parsing and preliminary calculation. Production metrics require full-length, representative PLC datasets and verified units.
