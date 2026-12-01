# Architecture — Analysis First, Hardware Later

## System under study

```text
 X setpoint ---> [X position PID] ---> [X servo angle/voltage] ---+
                                                                   |
                                                               [PLATE]
                                                                   |---> ball X feedback
 Y setpoint ---> [Y position PID] ---> [Y servo angle/voltage] ---+---> ball Y feedback
```

Servo voltage is mapped to **angle**, not angular velocity. Exact mapping, feedback units and coupling are TBD. The axis controllers run on the PLC; Python does not replace them.

## Proposed Python layers

```text
recorded CSV + trial metadata
        |
        v
  io / validation  ----> immutable raw trial archive
        |
        v
     preprocessing  (flag missing, noisy, irregular, truncated signals)
        |
        v
     metrics        (step detection, rise/overshoot/settling/IAE/effort)
        |
        +----> plots
        +----> comparative trial table, filter, sort, aggregate
        |
        v
     scoring / constrained optimization (later)
        |
        v
     candidate recommendation (NOT applied automatically)
        |
        v
    operator reviewed PLC adapter (future)
```

### Module boundaries (target architecture, not all implemented)

- `io.py` — read, validate, convert CSV/metadata to typed trial records.
- `metrics.py` — deterministic step-response measurements with explicit edge cases.
- `analysis.py` — filtering, sorting, aggregation and questions.
- `plots.py` — visualization and report charts (optional plotting dependency).
- `objective.py` — normalized constrained performance score.
- `optimizer.py` — conventional and optional ML candidate selection.
- `plc/` — future adapter; no initial gain-write API.

The starter currently contains a **small standard-library-only CLI**, not all of these modules. Keep computation independent of user interface so a future desktop view or web dashboard can reuse it.

## Two-loop testing strategy

- Keep Y loop in a documented stable configuration while tuning X; record `y_setpoint`, `y_position`, and `y_servo_v` alongside X.
- Make X steps small and repeatable; initial and terminal conditions must be specified.
- Compare several repeats per gain set to separate noise from real improvements.
- Do not silently assume X and Y are uncoupled or perfectly calibrated.

## Optimization objective (future)

Potential objective: `J = w_s*S + w_o*O + w_e*E + w_u*U + w_c*C` where the features are **normalized** settling time, overshoot, integrated error, control effort and cross-axis motion. Gate on safety constraints before ranking. Metrics must be defined consistently across step size, duration, setpoint direction, and units.

## Data and state handling

Raw trials are append-only inputs; derived results can be regenerated. A stable trial identifier should link data, metadata, code revision, measurement settings and plots. Do not cache or persist unsafe actuator commands as executable instructions.
