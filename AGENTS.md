# BNP AutoTune — Coding Agent Instructions

Read `README.md` and all files under `docs/` before major changes.

## Product identity

- Python data analysis and research software for a **2D ball-and-plate** (one ball, X and Y position-feedback PID controllers).
- Reviewed screenshots show **PD paths with filtering** and no integral term in the captured regions. Both SUB blocks form `position - reference`, and their outputs feed the derivative paths through LPFs. Full PID tuning remains a later objective. Overall feedback polarity and hidden block settings remain unverified; see `docs/PLC_INTEGRATION.md`.
- Each PID drives an **angle-commanded servo**, where command voltage maps to a position/angle; never describe it as velocity-controlled.
- Tune **one axis at a time** initially. Keep the other loop stable and measure cross-axis disturbance.
- The owner confirmed an Allen-Bradley CompactLogix 5380 with 5069-IF8 and 5069-OF4 modules. Verify firmware, port mode, tag scopes/I/O mappings, sample cadence, limits and calibration at the rig. Do not infer an X offset from displayed values.

## Current scope

Current milestone: commission PC-to-PLC communication, record a baseline X reference step, and support supervised gain/filter trials through the interface in docs/PLC_TRIAL.md. Keep the offline analyzer usable without the driver. Later work includes repeated-trial comparison, bounded optimization and the five-location dwell pattern.

## Safety and data integrity

- The operator uses powered Hand for supervised panel checks on this ball-and-plate rig, including the first same-gain approval. Use the live Hand permits, staged values and status to cue the local Start press. Selecting Off cancels a staged approval.

- Do not implement unattended live experiments, gain writes, output forcing, bypassed interlocks, or direct servo control without a separately reviewed interface and operator authorization.
- All candidate gains must be subject to explicit PLC-enforced bounds and a human approval step before testing. A Python safety check is not a substitute for physical/PLC interlocks.
- Keep raw measurements immutable. Treat examples as synthetic and label them accordingly.
- Never claim hardware test results or code test passes without running them.
- Use physically meaningful units and record sign conventions. Do not copy gains from the previous ball-and-beam apparatus.
- Preserve an offline-first architecture and avoid heavyweight dependencies until necessary.

## Engineering workflow

- Use [the routine whiteboard](docs/controller/diagram.html) as the visual aid for Studio 5000 routine walkthroughs. Update the same page for the routine under discussion and link it in the reply. Default to a static diagram with the project's tag and pin names, visible branch points, and scan order when it matters. Add interaction only when it helps explain behavior.
- Prefer a small change with tests and documentation over broad rewrites.
- Separate parsing/validation, metric computation, plotting, trial scoring, optimizer, and PLC adapter.
- Handle irregular timestamps, missing samples, saturated outputs, non-settling trials, and deviations in Y explicitly.
- Keep a stable machine-readable result export (JSON/CSV) as the project grows.
- Use unit tests and reproducible synthetic datasets; never confuse simulated results with real tests.
- Implement code only for the current milestone; document deferred features, especially closed-loop ML tuning.
