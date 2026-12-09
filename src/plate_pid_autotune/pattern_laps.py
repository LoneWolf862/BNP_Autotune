"""Time complete V0.2 SW_6 laps from the same reference edge to its recurrence."""
from itertools import groupby
from pathlib import Path

from .pattern import ALARMS, AUTO_PATTERN, DWELL, SETTINGS, at, capture_metadata, capture_rows

TARGETS = ((-6, 6.2), (6.3, 6.2), (0, 0), (6.3, -6), (-6, -6))
GOAL_S = 20.0


def station(row):
    return next((i for i, xy in enumerate(TARGETS) if at(row, *xy)), None)


def edge_duration(before_start, start, before_end, end):
    low = before_end["read_start_s"] - start["read_end_s"]
    high = end["read_end_s"] - before_start["read_start_s"]
    return (low + high) / 2, [low, high]


def measure_lap(rows, edges, max_gap):
    window = rows[edges[0] - 1:edges[-1] + 1]
    if any(row[key] != value for row in window for key, value in AUTO_PATTERN.items()):
        raise ValueError("Auto, SW_6 selection or axis permits changed")
    if any(row[k] != window[0][k] for row in window for k in SETTINGS):
        raise ValueError("tuning or offset changed")
    if any(b["read_end_s"] - a["read_start_s"] > max_gap for a, b in zip(window, window[1:])):
        raise ValueError("timing window exceeded")
    moves = []
    for xy, i, j in zip(TARGETS, edges[:-1], edges[1:], strict=True):
        duration, interval = edge_duration(rows[i-1], rows[i], rows[j-1], rows[j])
        if interval[1] < DWELL:
            raise ValueError("a move advanced before its required dwell could finish")
        moves.append(dict(target=xy, duration_s=duration, above_dwell_s=duration - DWELL,
                          limit_samples={k: sum(int(row[k]) for row in rows[i:j]) for k in ALARMS}))
    i, j = edges[0], edges[-1]
    duration, interval = edge_duration(rows[i-1], rows[i], rows[j-1], rows[j])
    verdict = "timing overlaps goal"
    if interval[1] < GOAL_S:
        verdict = "under goal"
    elif interval[0] >= GOAL_S:
        verdict = "at or above goal"
    return dict(lap_s=duration, polling_interval_s=interval, above_dwell_s=duration - len(TARGETS)*DWELL,
                goal_result=verdict, moves=moves)


def score_laps(folder, max_gap=.15):
    folder = Path(folder)
    meta = capture_metadata(folder, max_gap)
    rows = list(capture_rows(folder))
    issues, laps = [], []
    if meta.get("trial_outcome") != "recorded" or len(rows) != meta.get("sample_count"):
        issues.append("capture was interrupted or sample count differs")
    else:
        # Only the last group boundary of one lap can also be the first of the next.
        groups = [(key, next(items)[0]) for key, items in groupby(enumerate(rows), lambda v: station(v[1]))]
        anchors = [n for n in range(1, len(groups)) if groups[n-1][0] == 4 and groups[n][0] == 0]
        for first, last in zip(anchors, anchors[1:]):
            phase = groups[first:last+1]
            try:
                if [key for key, _ in phase] != [0, 1, 2, 3, 4, 0]:
                    raise ValueError("target sequence changed or a station was skipped")
                laps.append(measure_lap(rows, [index for _, index in phase], max_gap))
            except ValueError as exc:
                issues.append(f'lap starting near {rows[phase[0][1]]["time_s"]:.2f} s: {exc}')
    if not laps and not issues:
        issues.append("no full lap between consecutive upward Y reference changes")
    return dict(capture=str(folder), source=meta.get("source"), goal_s=GOAL_S,
                anchor="(-6,-6) to (-6,6.2)", laps=laps, issues=issues)
