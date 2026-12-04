# BNP AutoTune — Controller Review and PLC Questions

## Evidence and scope

**Reviewed 2026-12-04:** the owner supplied [pidx.png](controller/pidx.png) and [pidy.png](controller/pidy.png). The repository copies preserve the supplied image bytes. This review supersedes the earlier text-only account. Capture date, running controller revision and whether the displayed gains are still applied on hardware are unknown.

The shown regions contain separate X/Y **PD paths with filtering** and no visible integral term. This establishes what is drawn, not the absence of integral action or additional logic elsewhere in the PLC. It is not a stability assessment or a hardware test.

Owner-confirmed context: one ball on a two-axis plate; each controller regulates ball position and requests a servo **angle through voltage**, not motor velocity. Initial experiments tune X while keeping Y at a documented stable baseline. Python remains offline.

## Connections verified directly from the screenshots

For **both axes**, scaled position enters `SUB.SourceA` and reference enters `SUB.SourceB`. The shown subtraction therefore forms:

```text
e_PLC = scaled_position - reference
e_analysis = reference - measured_position = -e_PLC
```

The analyzer convention applies when its reference/position channels use those same scaled quantities. The signs of the final summation, analog conversion, servo linkage and sensor orientation are not shown; the subtraction order alone does **not** establish the overall negative-feedback polarity.

The SUB destination fans out to the error tag, the proportional multiplier, and the **first derivative-path LPF**. Thus the shown derivative acts on **filtered error**, not solely measured position. A reference step also changes the derivative-path input; its transient magnitude depends on settings not visible here.

```mermaid
flowchart LR
    Input["X_Input / Y_Input"] --> SCL["SCL: sensor scaling"]
    SCL --> Pos["X_pos / Y_pos"]
    SCL -->|"SourceA"| SUB["SUB: position - reference"]
    Ref["X_ref / Y_ref"] -->|"SourceB"| SUB
    SUB --> Err["X_Error / Y_Error"]
    SUB --> P["MUL: error × Kp"]
    SUB --> F1["First LPF"]
    F1 --> D["DERV: Gain = Kd"]
    D --> F2["Second LPF"]
    P -->|"In1"| Sum["SSUM"]
    F2 -->|"In2"| Sum
    Offset["Y_Offset = 3.26 (Y only shown)"] -->|"In4"| Sum
    Enable["Boolean function: HOA / axis switch"] -.->|"EnableIn"| Sum
    Sum --> Limit["HLL"]
    Limit --> Out["X_out / Y_out"]
```

This diagram traces the visible routine, not an exact discrete control equation. In particular, SSUM input coefficients/signs and internal offset settings have not been inspected.

| Stage / connection | X screenshot | Y screenshot |
|---|---|---|
| Sensor input → scaling | `X_Input → SCL_01.In` | `Y_Input → SCL_02.In` |
| Scaled position | `SCL_01.Out → X_pos` and `SUB_01.SourceA` | `SCL_02.Out → Y_pos` and `SUB_02.SourceA` |
| Reference | `X_ref → SUB_01.SourceB` | `Y_ref → SUB_02.SourceB` |
| Error destination | `SUB_01.Dest → X_Error`, `MUL_01.SourceA`, `LPF_03.In` | `SUB_02.Dest → Y_Error`, `MUL_02.SourceA`, `LPF_04.In` |
| Proportional gain | `X_kp → MUL_01.SourceB`, displayed **0.155** | `Y_kp → MUL_02.SourceB`, displayed **0.1** |
| Derivative chain | `LPF_03.Out → DERV_01.In`; `DERV_01.Out → LPF_01.In` | `LPF_04.Out → DERV_02.In`; `DERV_02.Out → LPF_02.In` |
| Derivative gain | `X_kd → DERV_01.Gain`, displayed **0.06** | `Y_kd → DERV_02.Gain`, displayed **0.04** |
| Summation inputs | `MUL_01.Dest → SSUM_01.In1`; `LPF_01.Out → In2` | `MUL_02.Dest → SSUM_02.In1`; `LPF_02.Out → In2` |
| Explicit offset | No X offset wire/tag visible | `Y_Offset → SSUM_02.In4`, displayed **3.26** |
| Enable path | `HOA` and `SW_2` feed a Boolean function connected to `SSUM_01.EnableIn` | `HOA` and `SW_1` feed a Boolean function connected to `SSUM_02.EnableIn` |
| Limited output | `SSUM_01.Out → HLL_01.In`; `HLL_01.Out → X_out` | `SSUM_02.Out → HLL_02.In`; `HLL_02.Out → Y_out` |
| Limit alarm tags | `HighAlarm → LAMP_5_G`; `LowAlarm → LAMP_6_B` | `HighAlarm → LAMP_7_Y`; `LowAlarm → LAMP_8_R` |

The displayed gains are observations, not recommended gains, allowable ranges or software defaults. Gain units, derivative time normalization, filter settings and offset units remain unknown. In particular, `Y_Offset = 3.26` is not yet a verified neutral servo voltage.

The Boolean function's exact truth table, inversions, enable/disable behavior and safety role must be checked in the full logic. Both input annotations show 1, but the function output displays `??`; the screenshot does not establish a valid enabled state. Alarm annotations show 0 at capture, but neither alarm names nor those values establish hardware interlocks or safe output bounds.

## Numerical annotations and their limits

The X screenshot shows `X_ref ≈ -6.0`, `X_pos ≈ -6.5806093`, and `X_Error ≈ -0.5806093`, consistent with the visible subtraction order. The displayed proportional result is approximately -0.08988439, consistent with the shown 0.155 multiplier.

Both reference annotations are approximately -6.0; their physical units are unspecified. Y position and error annotations do not reconcile exactly if treated as simultaneous samples. The HLL input/output annotations also differ slightly. These are screenshot annotations, not a synchronized time-series record; update timing and execution state are unknown. Do not infer a controller defect, clamp limits or a transfer function from those mismatches.

The X summation output is approximately 2.065 while its displayed P and filtered-D terms are negative. Consequently, an assumed equation `u = Kp*e + Kd*de/dt` is insufficient to explain the screenshot. **Do not infer an X offset value from this snapshot.** Inspect all SSUM parameters, hidden/disabled inputs and execution state. Likewise, Y's visible offset wire does not prove unit summation coefficients.

## Candidate offline-channel mapping

These are symbolic names visible in the screenshots, **not verified PLC addresses, sampling bindings or I/O mappings**.

| Offline CSV field | Candidate source | Verification still required |
|---|---|---|
| `time_s` | No timestamp source shown | Deterministic logging clock, cadence and export units |
| `x_setpoint` | `X_ref` | Scope/type and position units |
| `x_position` | `X_pos` / `SCL_01.Out` | Same scale/units as reference; capture timing |
| `y_setpoint` | `Y_ref` | Scope/type and position units |
| `y_position` | `Y_pos` / `SCL_02.Out` | Same scale/units as reference; capture timing |
| `x_servo_v` | Potentially `X_out` | Must verify this value represents actual command volts after all downstream conversions |
| `y_servo_v` | Potentially `Y_out` | Same verification; do not relabel arbitrary controller output units as volts |

Record `X_kp/X_kd/Y_kp/Y_kd` in the corresponding trial metadata only after confirming the values applied during that recording. Record actual offset/filter parameters and controller revision separately. The screenshots are documentation evidence; they are not a step-response dataset.

## Unknowns required before hardware integration

1. **PLC identity and timing:** vendor/model, firmware, software revision, task/scan period, execution order, DERV time basis, logging timestamp source and whether export is synchronous with the control task.
2. **Scaling and geometry:** SCL raw/scaled endpoints, sensor model/validity, X/Y position units, coordinate origin/direction, safe plate rectangle and ball-loss behavior.
3. **Control parameters:** all four LPF configurations, DERV equation and gain units, SSUM coefficients/signs/internal offsets, any hidden integral/other controller terms, enable/reset/hold behavior, mode transitions and current applied baseline gains.
4. **Actuation:** HLL high/low bounds and alarm semantics, downstream analog scaling, physical voltage limits, voltage-to-servo-angle and servo-to-plate-angle mappings, axis polarity, any rate limits and linkage geometry. No X neutral/bias value is established by the image.
5. **Safety:** approved gain/step/duration/edge limits, PLC-enforced rejection and abort logic, E-stop/manual recovery, safe disable behavior, sensor-loss handling, device-owner approval and Y disturbance limits.
6. **Recording and future interface:** approved local logging/export method, buffer capacity/freeze behavior, trial identity, operator/interventions, applied gains and revision. Future handshake tags and protocol remain TBD; Python polling is not a substitute for deterministic PLC acquisition.

The two shown position loops do not rule out additional servo/internal loops or PLC logic outside the capture. Obtain the full routine and block property dialogs plus one real offline recording with units before adding hardware integration. Python safety checks and HLL alarm labels alone are not physical protection or authorization to run trials.
