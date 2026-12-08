# BNP AutoTune milestones

| Milestone | Demonstration | Status |
|---|---|---|
| Offline analysis | Detect one X step, measure rise, settling, overshoot and Y disturbance, export a plot and machine-readable metrics | Implemented and tested with synthetic data |
| First connection | Confirm the existing 5380 port mode, match Python reads to Studio, record a locally commanded step | PC client installed and tested offline. Rig connection pending |
| Supervised PLC-timed step | Validate one request, optionally apply X gains and filters, step the effective X reference at a task boundary and freeze both axes' measurements | PC request and retrieval implemented. Studio mapping, PLC logic and hardware validation pending |
| Repeatable large steps | Establish the operating envelope, repeat positive and negative steps with Y held fixed, compare settling, overshoot, error and cross-axis disturbance | Requires real baseline trials |
| Gain optimization | Compare a bounded conventional search with optimizer suggestions against held-out repeat trials, then tune Y separately | Future |
| Five-location pattern | Record target coordinates and the allowed two-axis error. Reset dwell on any excursion. Time all five uninterrupted three-second holds plus travel and settling | Future |

Use the [commissioning guide](COMMISSIONING.md) for the first connection and the [Studio interface](PLC_TRIAL.md) for the second milestone at the rig. Record loop revision, filter units, module timing and scaling so that trials with different configurations can be distinguished. The original CSE 310 comparison, sorting and aggregation goals remain documented in [requirements](REQUIREMENTS.md).
