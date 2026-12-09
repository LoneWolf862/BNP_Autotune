"""Offline, one-parameter search using repeated SW_6 pattern observations."""
import argparse
from datetime import datetime
import json
import math
import statistics
import struct
import sys

from .pattern import GAINS, SETTINGS, score_capture
from .pattern_laps import score_laps


def plc_real(value):
    return struct.unpack(">f", struct.pack(">f", value))[0]


def candidate(current, desired, lower, upper, change):
    """Return an actual Logix REAL inside both the operating and movement bounds."""
    low, high = max(lower, current - change), min(upper, current + change)
    desired = min(high, max(low, desired))
    bits = struct.unpack(">I", struct.pack(">f", desired))[0]
    rounded = struct.unpack(">f", struct.pack(">I", bits))[0]
    if rounded < low or rounded > high:
        direction = 1 if rounded < low else -1
        if rounded == 0:
            bits = 1 if direction > 0 else 0x80000001
        else:
            bits += direction if rounded > 0 else -direction
        rounded = struct.unpack(">f", struct.pack(">I", bits))[0]
    if not low <= rounded <= high:
        raise ValueError("No representable REAL fits this change")
    return rounded


def recommend(captures, parameter, lower, upper, change):
    # Studio decimal entries and captured gains are compared as Logix REALs.
    lower, upper, change = (plc_real(value) for value in (lower, upper, change))
    if not all(map(math.isfinite, (lower, upper, change))) or not lower < upper or change <= 0:
        raise ValueError("Supply finite ordered operating limits and a positive maximum change")
    # Each item represents the applied configuration, in acquisition order.
    scores, times = {}, set()
    context = last_time = None
    for capture in captures:
        if capture.issues or not capture.legs:
            raise ValueError(f"{capture.path}: {'; '.join(capture.issues) or 'no complete legs'}")
        meta = capture.metadata
        if meta.get("source") != "experimental":
            raise ValueError("Gain proposals require experimental captures")
        controller = meta.get("controller") or {}
        if not controller.get("serial") or not meta.get("controller_revision"):
            raise ValueError("Capture a named controller and supply its project revision when recording")
        stamp = datetime.fromisoformat(meta["started_utc"])
        if stamp.utcoffset() is None or stamp in times or (last_time and stamp < last_time):
            raise ValueError("Provide unique recordings in chronological order")
        times.add(stamp)
        last_time = stamp
        for leg in capture.legs:
            applied = leg["settings"]
            signature = (controller, meta["controller_revision"], meta.get("position_unit"),
                         tuple(applied[k] for k in SETTINGS if k != parameter))
            if context is not None and context != signature:
                raise ValueError("Controller, revision, units or another setting differs between legs")
            context = signature
            current = applied[parameter]
            if not lower <= current <= upper:
                raise ValueError(f"Applied {parameter} {current:g} lies outside the supplied limits")
            scores.setdefault(current, []).append(leg)
    if not scores:
        raise ValueError("At least one measured configuration is required")
    for gain, legs in scores.items():
        if len(legs) < 2:
            raise ValueError(f"Record a second complete leg at {parameter} {gain:g} before a proposal")
    ranked = []
    for gain, legs in scores.items():
        ranked.append(dict(value=gain, legs=len(legs),
                           median_settle_s=statistics.median(v["settle_estimate_s"] for v in legs),
                           low_s=min(v["settle_interval_s"][0] for v in legs),
                           high_s=max(v["settle_interval_s"][1] for v in legs),
                           worst_x_overshoot=max(v["x_overshoot"] for v in legs),
                           worst_y_error=max(v["peak_y_error"] for v in legs)))
    best = ranked[0]
    for measured in ranked[1:]:
        if measured["high_s"] < best["low_s"]:
            best = measured
    incumbent = best["value"]
    result = dict(parameter=parameter, applied_in_last_capture=current,
                  best_measured=incumbent, measured=ranked, proposed_value=None)
    if current != incumbent:
        result.update(action="return_toward_best_for_local_review",
                      proposed_value=candidate(current, incumbent, lower, upper, change))
        return result
    for direction in (1, -1):
        value = candidate(current, current + direction * change, lower, upper, change)
        # Adjacent REAL rounding can make the reverse of a previous step differ by one ULP.
        if not any(math.isclose(value, tested, rel_tol=2e-7) for tested in scores):
            result.update(action="test_neighbor_for_local_review", proposed_value=value)
            return result
    result["action"] = "keep_best_at_this_step_size"
    return result


def main(argv):
    parser = argparse.ArgumentParser(prog="bnp-autotune pattern")
    sub = parser.add_subparsers(dest="operation", required=True)
    score = sub.add_parser("score", help="Measure the X-only leg including Y disturbance")
    laps = sub.add_parser("laps", help="Time the five SW_6 moves and check the under-20-second goal")
    search = sub.add_parser("next", help="Choose one one-axis candidate for local approval")
    for cmd in (score, laps, search):
        cmd.add_argument("captures", nargs="+", help="Raw pattern directories in chronological order")
        cmd.add_argument("--max-gap", type=float, default=.15, help="Maximum edge observation window (seconds)")
    search.add_argument("--parameter", choices=GAINS[:5], default="X_kp")
    search.add_argument("--min", dest="lower", required=True, type=float)
    search.add_argument("--max", dest="upper", required=True, type=float)
    search.add_argument("--change", type=float, required=True, help="Approved maximum change per trial")
    args = parser.parse_args(argv)
    try:
        if args.operation == "laps":
            report = [score_laps(path, args.max_gap) for path in args.captures]
            print(json.dumps(report, indent=2, allow_nan=False))
            return int(any(item["issues"] for item in report))
        captures = [score_capture(path, args.max_gap) for path in args.captures]
        if args.operation == "next":
            report = recommend(captures, args.parameter, args.lower, args.upper, args.change)
        else:
            report = [dict(capture=str(c.path), source=c.metadata.get("source"),
                           complete_legs=c.legs, issues=c.issues) for c in captures]
        print(json.dumps(report, indent=2, allow_nan=False))
        return int(args.operation == "score" and any(c.issues for c in captures))
    except (OSError, TypeError, ValueError, KeyError, OverflowError) as exc:
        print(f"Pattern tuning: {exc}", file=sys.stderr)
        return 1
