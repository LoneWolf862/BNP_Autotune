"""Command-line reporting for one offline X-axis step trial."""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from .export import export_report, validate_output_paths
from .io import load_trial
from .metrics import analyze_trial
from .models import AnalysisConfig


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["pattern"]:
        from .pattern_tune import main as pattern_main
        return pattern_main(argv[1:])
    parser = argparse.ArgumentParser(description="BNP AutoTune: offline X step-response analysis; no hardware control.")
    parser.epilog = "For the supervised V0.2 pattern tuner use bnp-autotune pattern --help."
    parser.add_argument("csv", type=Path, help="CSV containing one commanded X step")
    parser.add_argument("--metadata", type=Path, help="JSON metadata (default: same-stem .json if present)")
    parser.add_argument("--output-dir", type=Path, help="Report folder (default: reports/<CSV stem>)")
    parser.add_argument("--no-plot", action="store_true", help="Export metrics without a PNG")
    parser.add_argument("--reference-tolerance", type=float, default=1e-9, help="Allowed plateau variation in position units")
    parser.add_argument("--settling-fraction", type=float, default=0.02, help="Band as fraction of absolute step magnitude")
    parser.add_argument("--settling-absolute", type=float, default=0.0, help="Minimum band half-width in position units")
    parser.add_argument("--minimum-settled-duration-s", type=float, default=0.2, help="Required observed hold time; analysis choice")
    parser.add_argument("--steady-state-window-s", type=float, help="Final averaging window (default: final 20%% of post-step duration)")
    parser.add_argument("--gap-factor", type=float, default=1.5, help="Gap threshold relative to nominal or median sample period")
    args = parser.parse_args(argv)
    try:
        config = AnalysisConfig(args.reference_tolerance, args.settling_fraction, args.settling_absolute,
                                args.minimum_settled_duration_s, args.steady_state_window_s, args.gap_factor)
        trial = load_trial(args.csv, args.metadata)
        report = analyze_trial(trial, config)
        output = args.output_dir or Path("reports") / args.csv.stem
        paths = [output / "metrics.json", output / "metrics.csv"]
        if not args.no_plot:
            paths.append(output / "response.png")
        validate_output_paths(paths, trial.input_paths)
        if not args.no_plot:
            from .plots import plot_trial
            plot_trial(trial, report, paths[-1])
        export_report(report, output, trial.input_paths)
    except (OSError, ValueError, csv.Error, ImportError, FloatingPointError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    metrics = report["metrics"]
    print(f"BNP AutoTune | {report['trial_id']} | source={report['source']}")
    if report["source"] == "synthetic":
        print("SYNTHETIC DATA — no hardware measurements or tuning recommendations.")
    print(f"Step: {report['step']['amplitude']:g} {report['position_unit']} at {report['step']['time_s']:g} s")
    for name in ("rise_time_s", "overshoot_percent", "undershoot_percent", "settling_time_s",
                 "settling_status", "steady_state_error", "iae"):
        value = metrics[name]
        print(f"  {name}: {'unavailable (see status/quality flags)' if value is None else value}")
    if report["quality_flags"]:
        print("Quality flags: " + ", ".join(report["quality_flags"]))
    print(f"Reports: {output.resolve()}")
    return 0
