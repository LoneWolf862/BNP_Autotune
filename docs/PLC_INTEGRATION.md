# PLC Hardware / Logic Integration Checklist

**Status:** Pending physical PLC logic and documentation from the project owner. This file deliberately contains no invented tag addresses.

## Hardware and process

- PLC model, firmware, programming environment, scan/task rate and timestamp source.
- Plate geometry, ball sensor model/scaling, coordinate origin, X/Y axis orientation and safe travel rectangle.
- Servo model, command voltage range, neutral voltage, angle/voltage calibration, saturation, speed/rate limits, and linkage geometry.
- X/Y position units, sample rates, noise/filtering and sensor-loss indication.

## Controller implementation

- PID equations and discrete-time form for X and Y.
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
