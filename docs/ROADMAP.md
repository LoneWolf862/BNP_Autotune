# BNP AutoTune — Development Roadmap

Phase 1 is implemented for synthetic/offline validation. No hardware tests have been performed by this implementation. Controller evidence and unresolved parameters are recorded in PLC_INTEGRATION.md.

| Milestone | Focus | Deliverable | Current status |
|---|---|---|---|
| 0 | Plan and repository foundation | README, design, schema, risk boundaries, agent instructions, tiny CSV reader | Starter prepared |
| 1 | Offline step-response analyzer | Data validation, signed-step metrics, charts, JSON/CSV report, tests | Implemented; synthetic validation |
| 2 | CSE 310 comparative analysis | Trial dataset, two questions, filter/sort/aggregate, reproducible output | Planned |
| 3 | Baseline optimizer | Bounded conventional search in simulation or offline trial data | Planned |
| 4 | ML experiment | Bayesian/Gaussian-process candidate optimization with uncertainty and held-out checks | Optional research |
| 5 | PLC integration | Safe read-only acquisition, handshake, calibration, deterministic recording | After hardware review |
| 6 | Supervised autotuning | Operator-approved trials, PLC-enforced bounds and abort, robust trial logs | Future |
| 7 | Two-axis exploration | Tune Y separately, evaluate cross-axis coupling and multiobjective tradeoffs | Future |

## Next milestones

1. Complete the screenshot review with the full controller routine and block property dialogs. SUB input order and error-driven derivative paths are now documented; timing, filters, SSUM coefficients/X bias, overall polarity, limits and calibration remain unknown.
2. Obtain an actual offline recording with units, source, applied X/Y gains and controller revision; review quality flags and metric conventions with the operator.
3. Build a repeated-trial dataset and comparison report: filtering, sorting, aggregation, two engineering questions, and an explicit policy for invalid/non-settling trials.
4. Verify all CSE 310 Data Analysis requirements using the exact class rubric before submission.
5. Only after reliable measurements, consider offline bounded search and then Gaussian-process/Bayesian optimization. Live interfaces remain a separately reviewed later phase.

Do not start by implementing an ML model or PLC gain writing. A useful, reliable baseline is essential before a learning algorithm can optimize it.
