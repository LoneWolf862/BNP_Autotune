# BNP AutoTune — Coding Agent Instructions

Read `README.md` and all files under `docs/` before major changes.

## Product identity

- Python data analysis and research software for a **2D ball-and-plate** (one ball, X and Y position-feedback PID controllers).
- Current controllers appear **PD** from owner-reported screenshot observations; no visible integral term is reported. Full PID tuning remains a later objective. Verify block wiring and polarity before presenting the apparent `position - reference` error sign as confirmed.
- Each PID drives an **angle-commanded servo**, where command voltage maps to a position/angle; never describe it as velocity-controlled.
- Tune **one axis at a time** initially. Keep the other loop stable and measure cross-axis disturbance.
- The exact PLC vendor/model, tag names, I/O mappings, PID implementation, sample cadence, limits and calibration are **TBD** pending physical-system documentation. Do not invent them.

## Current scope

Offline CSV validation, filtering, performance metrics, graphs, repeated-trial comparison. Safe optimization comes later, and PLC communication last.

## Safety and data integrity

- Do not implement unattended live experiments, gain writes, output forcing, bypassed interlocks, or direct servo control without a separately reviewed interface and operator authorization.
- All candidate gains must be subject to explicit PLC-enforced bounds and a human approval step before testing. A Python safety check is not a substitute for physical/PLC interlocks.
- Keep raw measurements immutable. Treat examples as synthetic and label them accordingly.
- Never claim hardware test results or code test passes without running them.
- Use physically meaningful units and record sign conventions. Do not copy gains from the previous ball-and-beam apparatus.
- Preserve an offline-first architecture and avoid heavyweight dependencies until necessary.

## Engineering workflow

- Prefer a small change with tests and documentation over broad rewrites.
- Separate parsing/validation, metric computation, plotting, trial scoring, optimizer, and PLC adapter.
- Handle irregular timestamps, missing samples, saturated outputs, non-settling trials, and deviations in Y explicitly.
- Keep a stable machine-readable result export (JSON/CSV) as the project grows.
- Use unit tests and reproducible synthetic datasets; never confuse simulated results with real tests.
- Implement code only for the current milestone; document deferred features, especially closed-loop ML tuning.
