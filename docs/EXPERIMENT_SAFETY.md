# Safety & Experiment Control Boundaries

**Phase 1:** strictly offline CSV/JSON analysis and plotting. Reviewed screenshots show PD paths with filtering; full PID remains a future objective. The visible enable/HLL blocks do not establish verified interlocks, safe disable behavior or output limits. Report flags and supplied voltage bounds are diagnostics, not safety enforcement or authorization to test gains.

**This project will eventually influence physical hardware.** Optimizer outputs are recommendations, not commands to execute without review.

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
2. Python analyzes completed data **offline** at first.
3. Later integration may propose bounded gains; all requests need explicit operator authorization and PLC-side verification.
4. PLC records test data locally at its deterministic cadence; Python retrieves completed trials using a verified handshake.
5. The Y-axis remains controlled and its motion monitored while X gains are adjusted. Abort on unsafe deviations.

**No fully autonomous hardware testing** is approved by this project plan. Any later closed-loop optimizer requires separate safety review and authorization.
