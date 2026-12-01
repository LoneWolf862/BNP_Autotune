# Plate PID AutoTune

**Status: planning / Phase 0.** A Python project to analyze repeatable step responses and eventually tune PID gains on a two-axis, single-ball **ball-and-plate** apparatus. This is **not** the former ball-and-beam project.

The apparatus has separate X- and Y-position PID loops driving angle-commanded servos: servo input voltage represents commanded angle, **not motor speed**. Begin by tuning **X only**, with Y held at a known stable baseline and monitored for coupling. The choice of X is provisional; either single axis can be used without changing the analysis architecture.

## Project outcomes

1. Load step-response data locally, validate it, and generate useful plots and quantitative control metrics.
2. Compare repeatable experiments using a defined scoring method and answer two analysis questions.
3. Implement a conventional gain-search baseline against archived data/simulation, then explore Bayesian optimization as an optional extension.
4. Later integrate safely with the existing PLC to run supervised hardware-in-the-loop experiments.

**No hardware connection or controller-gain write is included in this starter package.** Real-time control remains on the PLC. Python is not a real-time controller.

## Documentation

- [Requirements](docs/REQUIREMENTS.md) — scope, acceptance criteria, course evidence.
- [Architecture](docs/ARCHITECTURE.md) — components and data flow.
- [Data format](docs/DATA_FORMAT.md) — proposed CSV schema and metric definitions.
- [Experiment safety](docs/EXPERIMENT_SAFETY.md) — boundaries before physical tests.
- [Roadmap](docs/ROADMAP.md) — incremental milestones and deliverables.
- [PLC integration questions](docs/PLC_INTEGRATION.md) — questions to resolve when the controller logic is available.
- [Contributor/Codex instructions](AGENTS.md).

## Planned workflow

```text
PLC real-time X/Y PID -> locally recorded step trial -> exported CSV
                                            |
                                            v
                                  Python validation and metrics
                                            |
                                      plots / report
                                            |
                                 offline optimization candidates
                                            |
                               operator-reviewed future PLC trial
```

## Try the starter analysis (illustrative synthetic data only)

This package includes a minimal, offline CSV reader and basic first-pass calculations. The sample under `data/examples/` is **synthetic**, not a measurement and not suitable for tuning hardware.

```bash
python plate_pid_autotune.py data/examples/synthetic_x_step.csv
python -m unittest discover -s tests -v
```

The starter uses Python's standard library only. The proposed later plotting / data analysis / optimization dependencies are **not installed or required yet**; evaluate NumPy, pandas, Matplotlib, SciPy, and an optimization library when justified. The starter calculations are intentionally limited, not a finished autotuner.

## CSE 310 — Data Analysis

Target: a reproducible dataset of trials, cleaning/filtering, sorting, aggregation, answers to at least two engineering questions, and visualizations/analysis. Map the final implementation to the professor's **exact** module rubric before submission, rather than assuming this plan alone establishes compliance. Record actual work performed and source/video evidence.

## Naming / licensing

Proposed repo: `LoneWolf862/plate-pid-autotune` (suggested project name **Plate PID AutoTune**). No license has been selected; choose one intentionally before public distribution.
