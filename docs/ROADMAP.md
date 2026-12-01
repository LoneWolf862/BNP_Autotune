# Development Roadmap

Statuses describe planned work, not verified functionality.

| Milestone | Focus | Deliverable | Current status |
|---|---|---|---|
| 0 | Plan and repository foundation | README, design, schema, risk boundaries, agent instructions, tiny CSV reader | Starter prepared |
| 1 | Offline step-response analyzer | Data validation, robust metrics, charts, per-trial report, tests | Planned |
| 2 | CSE 310 comparative analysis | Trial dataset, two questions, filter/sort/aggregate, reproducible output | Planned |
| 3 | Baseline optimizer | Bounded conventional search in simulation or offline trial data | Planned |
| 4 | ML experiment | Bayesian/Gaussian-process candidate optimization with uncertainty and held-out checks | Optional research |
| 5 | PLC integration | Safe read-only acquisition, handshake, calibration, deterministic recording | After hardware review |
| 6 | Supervised autotuning | Operator-approved trials, PLC-enforced bounds and abort, robust trial logs | Future |
| 7 | Two-axis exploration | Tune Y separately, evaluate cross-axis coupling and multiobjective tradeoffs | Future |

## First coding iteration

1. Confirm unit conventions and representative CSV samples from the actual ball-and-plate PLC.
2. Implement a robust loader, informative errors, and step detection.
3. Implement metrics with definition-based tests, including negative steps and never-settling cases.
4. Add graphs and a trial-comparison report.
5. Verify all Data Analysis module requirements using the exact class rubric.

Do not start by implementing an ML model or PLC gain writing. A useful, reliable baseline is essential before a learning algorithm can optimize it.
