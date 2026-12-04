# BNP AutoTune — Controller Review and PLC Questions

**Status:** Offline analysis only. The owner supplied a textual account of PLC screenshots for Phase 1. The screenshots/logic export themselves were not attached to this request or present in this repository, so block connections and polarity have **not** been independently verified. No tag addresses, vendor/model, timing, calibration or limits are inferred.

## Confirmed project information (owner-provided)

- A two-axis ball-and-plate apparatus carries one ball, with separate X/Y position-feedback controllers.
- Servo command voltage requests position/angle, not motor velocity.
- Initial experiments tune X only, maintaining a fixed stable Y baseline and recording cross-axis motion.
- Real-time control remains on the PLC; Python analyzes completed recordings offline.

These are project facts supplied by the owner, not hardware test results from this software.

## Reported screenshot observations — pending direct verification

| Item | Reported observation | Evidence status |
|---|---|---|
| X controller | `X_kp` approximately 0.155; `X_kd` approximately 0.06 | Owner's account of screenshots; units/discrete form unknown |
| Y controller | `Y_kp` approximately 0.1; `Y_kd` approximately 0.04 | Same; do not treat as approved limits or recommendations |
| Y output offset | `Y_Offset` approximately 3.26 | Signal location/units and relation to neutral voltage unverified |
| Control law | Appears PD; no visible integral term reported | Full routine needed before confirming absence of integral action |
| Error sign | Appears `position - reference` | SUB input order and downstream polarity must be checked |

Reported X Function Block Diagram components are `SCL` (sensor scaling), `SUB` (position error), `MUL` (proportional gain), `LPF`, `DERV`, a further `LPF` (derivative-path processing), `SSUM` (terms/offset), and `HLL` (limiting). Y reportedly uses similar logic. This list does **not** establish wiring order, which signal is differentiated, the summation signs or exact filter equations.

The analyzer's signed error convention is **reference minus position**, independent of the unverified PLC error convention. Observed gains are documented here only; they are not defaults in software or copied into synthetic trial metadata. We are initially evaluating/tuning an existing apparent **PD** controller; BNP AutoTune retains its longer-term PID research objective.

## Engineering assumptions and direct-review checklist

The offline contract assumes each file contains one stable commanded X reference step and that each measured/reference pair uses consistent units. These are analysis requirements, not verified PLC behavior.

When screenshots or the full routine become available:

1. Trace `SCL` output and both `SUB` inputs; establish position/reference polarity and coordinate signs.
2. Trace the derivative input (position or error), both `LPF` settings, `DERV` timing/scaling, and all `SSUM` signs/offsets.
3. Verify `HLL` bounds and any downstream analog scaling, axis inversions, mode logic, rate limits, or hidden integral action.
4. Record task period, timestamp origin, gain units, controller revision and exact applied baseline gains.
5. Verify voltage-to-servo-angle and servo-to-plate-angle mappings under an approved hardware procedure.

Until then the approximate gain values and suspected error sign remain observations, not confirmed equations.

## Hardware and process

- PLC model, firmware, programming environment, scan/task rate and timestamp source.
- Plate geometry, ball sensor model/scaling, coordinate origin, X/Y axis orientation and safe travel rectangle.
- Servo model, command voltage range, neutral voltage, angle/voltage calibration, saturation, speed/rate limits, and linkage geometry.
- X/Y position units, sample rates, noise/filtering and sensor-loss indication.

## Controller implementation

- Exact PD equations and discrete-time form for X and Y; confirm whether any integral action exists elsewhere.
- Kp/Ki/Kd currently used, limits, any gain scheduling, integrator clamping/anti-windup, derivative filtering and setpoint weighting.
- Output mapping (PID signal to voltage to servo angle to plate angle), saturation and polarity.
- Initial/target setpoint generation, step trigger, hold time, settling conditions and fault recovery.
- Whether there are any nested loops; **current assumption is exactly two ball-position loops, one per axis**.

## Experiment data handling

- Whether samples are logged in PLC arrays/buffers, controller trends, historian, external DAQ or manual CSV export.
- Timebase, sample count/capacity and safe buffer-freeze method.
- Candidate handshake states: idle → configured → armed → running → complete/failed → retrieved; exact tags TBD.
- Communication path (e.g., EtherNet/IP if confirmed), credentials/access boundaries, read-only first.
- Trial metadata: gain values, direction/magnitude, timebase, operator, revision, abort reason.

## Safety acceptance

- Approved initial gain and range, maximum step and trial time, edge/fault conditions, stop methods, manual override, device-owner authorization.

## Answers needed before first hardware code

Provide screenshots/export or descriptions of the PLC's routines and tag mappings, plus an actual short recording with units. We will revise the specs to match verified wiring/logic before introducing a PLC adapter.
