"""Fabricated tag streams exercise the chart tuner without a driver or motion."""
import csv
import html
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from plate_pid_autotune.pattern import AUTO_PATTERN, BOOLS, LIMIT_TAGS, PROFILE, TAGS, record_pattern, score_capture
from plate_pid_autotune.pattern_laps import TARGETS, score_laps
from plate_pid_autotune.pattern_tune import candidate, plc_real, recommend


class PatternTests(unittest.TestCase):
    def test_gain_whiteboard_copies_the_standalone_routine(self):
        folder = Path(__file__).resolve().parents[1] / "docs" / "controller"
        page = (folder / "diagram.html").read_text(encoding="utf-8")
        button = re.search(r'<button id="copy-gain"[^>]*data-copy-target="([^"]+)"', page)
        self.assertIsNotNone(button)
        field = re.search(r'<textarea id="' + re.escape(button[1]) + r'"[^>]*>(.*?)</textarea>', page, re.S)
        self.assertIsNotNone(field)
        routine = (folder / "Trial_ApproveXKp.st").read_text(encoding="utf-8")
        self.assertEqual(html.unescape(field[1]).strip(), routine.strip())
        self.assertTrue(routine.startswith("(* MainProgram / Trial_ApproveXKp."))

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.seq = 0

    def rows(self, gain=1, travel=.8):
        rows = []
        for index in range(round((3 + travel) / .05) + 2):
            t = index * .05
            row = dict.fromkeys(TAGS, 0)
            row.update(AUTO_PATTERN, time_s=t + .001, read_start_s=t, read_end_s=t + .002,
                       X_kp=gain, x_setpoint=-6, y_setpoint=-6, x_position=-6, y_position=-6)
            rows.append(row)
        rows[0].update(x_setpoint=6.3, x_position=6.3)
        rows[1].update(x_position=5.8, y_position=-5.5)
        rows[2]["x_position"] = -6.2
        rows[-1]["y_setpoint"] = 6.2
        return rows

    def save(self, rows, **meta):
        self.seq += 1
        folder = self.root / str(self.seq)
        folder.mkdir()
        with (folder / "trial.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        metadata = dict(capture_profile=PROFILE, source="synthetic", trial_outcome="recorded",
                        controller={"serial": "FAKE"}, controller_revision="test fixture",
                        started_utc=f"2026-01-01T00:00:{self.seq:02d}+00:00", sample_count=len(rows))
        metadata.update(meta)
        (folder / "trial.json").write_text(json.dumps(metadata))
        return score_capture(folder)

    def pair(self, gain, travel):
        pairs = [self.save(self.rows(gain, travel)) for _ in range(2)]
        for recording in pairs:
            # Exercise experimental-only admission in memory using test data.
            recording.metadata["source"] = "experimental"
        return pairs

    def search(self, captures):
        return recommend(captures, "X_kp", .5, 1.5, .125)

    def test_observed_chart_time_and_cross_axis(self):
        c = self.save(self.rows())
        self.assertFalse(c.issues)
        leg, = c.legs
        self.assertAlmostEqual(leg["leg_s"], 3.8)
        self.assertAlmostEqual(leg["settle_estimate_s"], .8)
        self.assertAlmostEqual(leg["peak_y_error"], .5)
        self.assertAlmostEqual(leg["x_overshoot"], .2)
        self.assertLess(leg["settle_interval_s"][0], .8)
        self.assertGreater(leg["settle_interval_s"][1], .8)
        with self.assertRaisesRegex(ValueError, "experimental"):
            self.search([c])

    def test_baseline_candidate_and_return(self):
        history = self.pair(1, .8)
        first = self.search(history)
        self.assertEqual(first["proposed_value"], 1.125)
        history.extend(self.pair(1.125, .5))
        better = self.search(history)
        self.assertEqual((better["best_measured"], better["proposed_value"]), (1.125, 1.25))
        history.extend(self.pair(1.25, .55))
        self.assertEqual(self.search(history)["proposed_value"], 1.125)
        history.extend(self.pair(1.125, .5))
        self.assertEqual(self.search(history)["action"], "keep_best_at_this_step_size")

    def test_reject_invalid_legs(self):
        for change in (dict(SW_2=0), dict(E_STOP=1), dict(HOA=0), dict(Y_ki=.4),
                       dict(LAMP_6_B=1), dict(x_setpoint=0)):
            rows = self.rows()
            rows[12].update(change)
            self.assertTrue(self.save(rows).issues, change)
        rows = self.rows()
        del rows[10:18]
        self.assertTrue(self.save(rows).issues)
        self.assertTrue(self.save(self.rows()[:-1]).issues)
        self.assertTrue(self.save(self.rows(), trial_outcome="interrupted").issues)

    def test_duplicate_different_configuration_and_missing_repeat(self):
        baseline = self.pair(1, .8)
        with self.assertRaisesRegex(ValueError, "second complete"):
            self.search(baseline[:1])
        with self.assertRaisesRegex(ValueError, "unique"):
            self.search([baseline[0], baseline[0]])
        different = self.pair(1.125, .5)
        different[0].legs[0]["settings"]["Y_kp"] = 2
        with self.assertRaisesRegex(ValueError, "another setting"):
            self.search(baseline + different)

    def test_bounded_real_rounding(self):
        for current, lo, hi in [(1., .5, 1.009), (-1., -1.009, -.5)]:
            for direction in (-1, 1):
                value = candidate(current, current + direction, lo, hi, .01)
                self.assertLessEqual(abs(value - current), .01)
                self.assertTrue(lo <= value <= hi)

    def test_studio_decimal_limit_matches_measured_real(self):
        baseline = self.pair(plc_real(.16), .8)
        report = recommend(baseline, "X_kp", .16, .2, .01)
        self.assertGreater(report["proposed_value"], report["best_measured"])

    def lap_rows(self, samples):
        template = self.rows()[0]
        sequence = [4] + [i for i in range(5) for _ in range(samples)] * 2 + [0]
        rows = []
        for index, state in enumerate(sequence):
            t = index * .05
            x, y = TARGETS[state]
            rows.append(dict(template, time_s=t+.001, read_start_s=t, read_end_s=t+.002,
                             x_setpoint=x, y_setpoint=y, x_position=x, y_position=y))
        return rows

    def test_lap_goal_accounts_for_timestamp_uncertainty(self):
        for samples, verdict in ((79, "under goal"), (80, "timing overlaps goal"), (81, "at or above goal")):
            rows = self.lap_rows(samples)
            rows[5]["LAMP_5_G"] = 1
            result = score_laps(self.save(rows).path)
            self.assertFalse(result["issues"])
            self.assertEqual(len(result["laps"]), 2)
            lap = result["laps"][0]
            self.assertAlmostEqual(lap["lap_s"], 5*samples*.05)
            self.assertEqual(lap["goal_result"], verdict)
            self.assertEqual(lap["moves"][0]["limit_samples"]["LAMP_5_G"], 1)

    def test_laps_exclude_invalid_sequences_modes_and_partial_laps(self):
        for fault in (dict(HOA=0), dict(x_setpoint=99), dict(X_kp=.5)):
            rows = self.lap_rows(75)
            rows[50].update(fault)
            result = score_laps(self.save(rows).path)
            self.assertEqual(len(result["laps"]), 1)
            self.assertTrue(result["issues"])
        self.assertFalse(score_laps(self.save(self.lap_rows(75)[:200]).path)["laps"])

    def test_read_only_recorder_to_score(self):
        rows = self.rows()
        fields = TAGS | LIMIT_TAGS
        class Reader:
            info = {"serial": "FAKE"}
            tags = {tag: {} for tag in fields.values()}

            def read(self, *tags):
                self.assert_tags(tags)
                row = rows.pop(0)
                return [SimpleNamespace(value=bool(row[k]) if k in BOOLS else row.get(k, 1.23), error=None)
                        for k in fields]

        plc = Reader()
        plc.assert_tags = lambda tags: self.assertEqual(tuple(fields.values()), tags)
        times = [0.]
        for row in rows:
            times.extend([row["time_s"], row["read_start_s"], row["read_end_s"]])
        with patch("plate_pid_autotune.plc_record.time.perf_counter", side_effect=times), \
                patch("plate_pid_autotune.plc_record.time.sleep"):
            record_pattern(plc, self.root / "raw", 90, .05, None, "fixture", 1, command_traces=True)
        self.assertFalse(rows)
        capture = score_capture(self.root / "raw")
        self.assertFalse(capture.issues)
        self.assertEqual(len(capture.legs), 1)
        with (capture.path / "trial.csv").open() as raw:
            self.assertEqual(next(csv.DictReader(raw))["X_limit_Out"], "1.23")
