# BNP AutoTune — Requirements

Python 3.11+. The immediate milestone is CompactLogix 5380 communication, supervised step requests and two-axis acquisition. The offline analyzer supports this milestone and the original course work. The long-term performance measure is elapsed time through five locations with a continuous three-second dwell at each.

## Project concept

Build a reusable Python tool that evaluates step responses from an existing PLC-controlled **ball-and-plate** rig. Two position-feedback loops regulate ball **X and Y position**; the reviewed screenshots show PD paths with filtering and no integral term in the captured regions. Each loop requests a servo angle using an analog voltage. Begin with supervised **X-axis PD** trials while maintaining a fixed, stable Y controller. Eventually tune Y and study X/Y coupling and full PID. See the evidence distinctions in [PLC_INTEGRATION.md](PLC_INTEGRATION.md).

## Phase 1 delivery status

R-001 through R-004 and R-008 are implemented for one offline X reference step per file, including optional Y/servo data, explicit unknown units, versioned JSON/CSV reports and Matplotlib plots. Raw samples are preserved; validation never silently repairs them. Tests and bundled demonstrations use synthetic data only. Exact definitions, limitations and quality flags are in [DATA_FORMAT.md](DATA_FORMAT.md).

R-005/R-006 and the comparative part of R-007 remain **Phase 2**: trial filtering, sorting, aggregation and two engineering questions. Single-trial JSON/CSV is available now. No claim of full course-rubric compliance or hardware verification is made.

## Priority 0 — reproducible offline analysis (course MVP)

- **R-001** Import experiment CSV files; validate required fields, units, monotonic time, and signal quality. Do not silently repair incorrect data.
- **R-002** Preserve raw trials; store trial metadata separately or beside each trial, including active axis, PID gains, control mode, sample interval, initial/target setpoint, experiment date, source, and hardware/procedure revision where known.
- **R-003** Detect/identify step time and compute at least rise time, overshoot/undershoot, settling time, final steady-state error, IAE, and a clearly defined control-effort metric. Handle non-settling trials by reporting `not settled` rather than inventing times.
- **R-004** Plot measured and commanded X response; include Y response and X/Y actuator commands when available.
- **R-005** Filter trials (e.g. valid/tripped, gain ranges, target step size, overshoot threshold); sort trial results by scores or metrics; aggregate repeated trials (mean/spread, counts).
- **R-006** Answer two quantitative questions (suggested): *Which tested gains minimize settling time under an overshoot limit?* and *How does increasing derivative gain correlate with overshoot and cross-axis disturbance?* The second answer must acknowledge confounding and small sample sizes.
- **R-007** Produce a documented human-readable comparison and machine-readable summary that can be reproduced offline.
- **R-008** Include automated tests for sign-sensitive overshoot, negative steps, irregular timestamps, initial errors, non-settling responses, and missing data.

## Priority 1 — optimization prototype (after reliable analysis)

- **R-101** Define a documented objective with normalized metrics, hard safety constraints, and a penalty for invalid/unsafe trials. Do not treat arbitrary metric units as comparable weights.
- **R-102** Implement a conventional baseline search on **simulation or reviewed historical trials**, without direct hardware writes.
- **R-103** Investigate Bayesian optimization / Gaussian-process surrogate modeling as an optional ML strategy; log uncertainty, candidate bounds, and why a suggestion was selected.
- **R-104** Compare optimizer recommendations against held-out/repeated experiment outcomes; do not claim ML outperforms baseline without evidence.

## Current commissioning requirements

- **R-201** PLC owns the deterministic control task and timed trial acquisition (sample period TBD). Python reads completed datasets through the [trial handshake](PLC_TRIAL.md). PC-timed polling supports initial inspection.
- **R-202** Gain writes and tests require reviewed limits, stable reset conditions, an operator authorization step, PLC-side guard conditions, and a safe abort/fault path.
- **R-203** Track both axes even when tuning one to detect coupling; stop/reject trials that leave the approved safe area.
- **R-204** Record the exact controller implementation including sample times, derivative filtering, anti-windup, saturation, scaling and sign; algorithm comparisons are meaningless without this.

## Exclusions for the first sprint

No Python real-time servo control; no unsupervised hardware optimization; no guaranteed complete dynamic model; no simultaneous two-axis retuning; no cloud/LLM requirement; no automatic deployment of model-selected gains.

## Minimum acceptance demonstration

Take a documented CSV representing an X-axis step; show load/validation, measured and reference responses, computed metrics, a filtered and ranked table across trials, and an aggregate comparison. Clearly mark synthetic data vs instrumented data. The stretch is optimization, not a precondition for a useful analyzer.

## Academic evidence

The course's specific five Data Analysis criteria must be checked against the official description before final submission. Planned mapping: **dataset acquisition/processing, two analytical questions, filtering, sorting, aggregation**, with visualization and/or optimization as possible stretch. Public repository, README, recorded demo/code walkthrough, sprint plan, and truthful hours remain separate deliverables.
