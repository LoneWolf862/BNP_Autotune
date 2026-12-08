# Safety & Experiment Control Boundaries

The commissioning client reads existing tags and can request one supervised X step through the [PLC trial interface](PLC_TRIAL.md). Implement and verify the PLC-side guards, transition and recovery behavior on the school workstation before enabling that interface. The visible enable/HLL blocks in the screenshots leave the actual interlocks and output limits unresolved.

## Before running live trials

- Confirm plate geometry, axis limits, ball detection behavior and reliable manual recovery.
- Establish safe initial setpoint, minimum margin from edges, allowed step magnitude and Y disturbance limits.
- Determine allowed servo-voltage range, servo-angle mapping, plate orientation and axis signs. Never assume 0 V means a particular angle.
- Confirm PLC output clamps, fault/watchdog behavior, anti-windup, manual/auto transitions, E-stop and hardware power removal with a responsible operator/instructor.
- Define absolute gain bounds and rate-of-change limits. The PLC must reject invalid commands even if Python fails.
- Determine what happens on invalid sensor feedback, ball loss, network drop, servo saturation, unexpected oscillation and application crash.
- Start with an already stable controller and conservative steps; collect multiple repeat trials before expanding search.
- Log all candidate gains, operator approval, actual gains applied, timestamps, fault flags and operator interventions.

## Safe architecture

1. Real-time PD/PID, output limits, fault monitoring and stop action live in PLC/hardware.
2. Python records PC-timed observations for initial mapping and analyzes completed data offline.
3. A tuning request needs a locally armed trial and PLC-side validation of the complete candidate.
4. PLC records test data locally at its deterministic cadence; Python retrieves completed trials using a verified handshake.
5. The Y-axis remains controlled and its motion monitored while X gains are adjusted. Abort on unsafe deviations.

**No fully autonomous hardware testing** is approved by this project plan. Any later closed-loop optimizer requires separate safety review and authorization.
