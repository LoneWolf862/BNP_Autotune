"""Offline commissioning regressions, using an in-memory Logix endpoint."""
from contextlib import redirect_stdout, redirect_stderr
import csv
import io
import json
from pathlib import Path
import re
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from plate_pid_autotune.io import load_trial
from plate_pid_autotune.metrics import analyze_trial
from plate_pid_autotune.models import AnalysisConfig
from plate_pid_autotune.plc_cli import probe, verify_scratch
from plate_pid_autotune.plc_record import record
from plate_pid_autotune.plc_trial import fetch, status, step


def reply(value=None, error=None):
    return SimpleNamespace(value=value, error=error, type="REAL")


class FakePLC:
    info = {"product_name": "Test fixture", "serial": "FAKE"}

    def __init__(self):
        self.tags = {"BNP_Status": [1, 19, 1, 0], "BNP_Count": 0, "BNP_PeriodUs": 50000}
        self.writes = []

    def read(self, *tags):
        if len(tags) > 1:
            return [self.read(t) for t in tags]
        match = re.fullmatch(r"(\w+)\[(\d+)\]\{(\d+)\}", tags[0])
        if match:
            tag, start, count = match.groups()
            values = self.tags[tag][int(start):int(start) + int(count)]
            return reply(values[0] if count == "1" else values)
        if tags[0] not in self.tags:
            return reply(error="Missing tag")
        return reply(self.tags[tags[0]])

    def write(self, tag, request):
        self.writes.append((tag, request))
        self.tags["BNP_Accepted"] = request.copy()
        self.tags["BNP_Status"][2] = 2
        return reply()

    def finish(self, count=12):
        self.tags.update(BNP_Count=count, BNP_TimeUs=[50000 * i for i in range(count)],
                         BNP_XRef=[0, 0] + [2] * (count - 2),
                         BNP_XPos=[0, 0, 0, 1] + [2] * (count - 4),
                         BNP_YRef=[1] * count, BNP_YPos=[1] * count,
                         BNP_Applied=[0.25] * 8)
        self.tags["BNP_Status"][2] = 3


class TestPLC(unittest.TestCase):
    def setUp(self):
        self.plc = FakePLC()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name) / "capture"

    def test_probe_mixed_tags_and_scalar_zero(self):
        self.plc.tags["X_ref"] = 0
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(probe(self.plc, ["X_ref"]), 0)
            self.assertEqual(probe(self.plc, ["X_ref", "missing"]), 1)
        self.assertIn("X_ref [REAL] = 0", out.getvalue())
        self.assertIn("missing", err.getvalue())
        self.assertFalse(self.plc.writes)

    def test_changed_tuning_is_one_request_and_binary32_echo(self):
        self.assertEqual(step(self.plc, 19, -2.1, [0.15, 0.04, 3.5, 4.5]), "running")
        [(name, sent)] = self.plc.writes
        self.assertEqual(name, "BNP_Request")
        self.assertAlmostEqual(sent["TargetX"], -2.1, places=6)
        self.assertAlmostEqual(sent["Kp"], 0.15)
        self.assertEqual((sent["ChangeTuning"], sent["PostFilter"]), (1, 4.5))
        with self.assertRaises(ValueError):
            step(self.plc, 19, -2.1, None)
        self.assertEqual(len(self.plc.writes), 1)

    def test_scratch_requires_dint_and_confirms_changed_readback(self):
        def dint(value):
            return SimpleNamespace(value=value, error=None, type="DINT")
        with patch.object(self.plc, "read", side_effect=[dint(0), dint(42)]) as read, \
             patch.object(self.plc, "write", return_value=reply()) as write, redirect_stdout(io.StringIO()):
            verify_scratch(self.plc, 42)
            write.assert_called_once_with("BNP_CommsTest", 42)
            self.assertEqual([call.args for call in read.call_args_list], [("BNP_CommsTest",)] * 2)
        with patch.object(self.plc, "read", return_value=reply(0)):
            with self.assertRaisesRegex(ValueError, "DINT"):
                verify_scratch(self.plc, 42)
        self.assertFalse(self.plc.writes)

    def test_no_write_for_bad_input_stale_arm_or_bad_version(self):
        for request in [(18, 2, None), (19, float("nan"), None), (19, 1, [0, 0, 0, 1e100])]:
            with self.assertRaises(ValueError):
                step(self.plc, *request)
        self.plc.tags["BNP_Status"][0] = 2
        with self.assertRaises(ValueError):
            step(self.plc, 19, 2, None)
        self.assertFalse(self.plc.writes)

    def test_timeout_does_not_retry(self):
        with patch.object(self.plc, "write", return_value=reply()) as write, \
             patch("plate_pid_autotune.plc_trial.time.monotonic", side_effect=[0, 6]):
            with self.assertRaisesRegex(ValueError, "timed out"):
                step(self.plc, 19, 2, None)
            write.assert_called_once()

    def test_rejected_or_wrong_echo_fails(self):
        def reject(tag, request):
            self.plc.tags["BNP_Status"] = [1, 19, 4, 10]
            return reply()
        with patch.object(self.plc, "write", side_effect=reject):
            with self.assertRaisesRegex(ValueError, "fault 10"):
                step(self.plc, 19, 2, None)
        self.plc.tags["BNP_Status"] = [1, 19, 1, 0]
        with patch("plate_pid_autotune.plc_trial.read", wraps=self.read_wrong_echo):
            with self.assertRaisesRegex(ValueError, "differ"):
                step(self.plc, 19, 2, None)

    def read_wrong_echo(self, plc, name):
        return {} if name == "BNP_Accepted" else plc.read(name).value

    def test_fetch_to_analyzer_across_chunk_boundary(self):
        step(self.plc, 19, 2, None)
        self.plc.finish(257)
        self.assertEqual(fetch(self.plc, 19, self.out, "cm", "fixture"), ("complete", 257))
        trial = load_trial(self.out / "trial.csv")
        self.assertEqual(trial.metadata["requested"]["ChangeTuning"], 0)
        self.assertEqual(trial.metadata["controller"]["serial"], "FAKE")
        self.assertEqual(trial.metadata["kp_x"], 0.25)
        report = analyze_trial(trial, AnalysisConfig())
        self.assertAlmostEqual(report["step"]["time_s"], 0.1)
        self.assertAlmostEqual(report["metrics"]["settling_time_s"], 0.1)
        with self.assertRaises(FileExistsError):
            fetch(self.plc, 19, self.out)

    def test_generation_changes_during_transfer(self):
        step(self.plc, 19, 2, None)
        self.plc.finish()
        with patch("plate_pid_autotune.plc_trial.status",
                   side_effect=[(19, "complete", 0), (20, "armed", 0)]):
            with self.assertRaisesRegex(ValueError, "changed"):
                fetch(self.plc, 19, self.out)
        self.assertFalse(self.out.exists())

    def test_bad_count_truncated_buffer_and_repeated_time(self):
        step(self.plc, 19, 2, None)
        for tag, value in [("BNP_Count", 1000000), ("BNP_XRef", [1]),
                           ("BNP_TimeUs", [0] * 12)]:
            self.plc.finish()
            self.plc.tags[tag] = value
            with self.assertRaises(ValueError):
                fetch(self.plc, 19, self.out)
            self.assertFalse(self.out.exists())

    def test_aborted_zero_row_request_retains_fault_without_stale_gains(self):
        step(self.plc, 19, 2, None)
        self.plc.tags["BNP_Status"] = [1, 19, 4, 10]
        self.assertEqual(fetch(self.plc, 19, self.out), ("aborted", 0))
        meta = json.loads((self.out / "trial.json").read_text())
        self.assertEqual((meta["trial_outcome"], meta["fault_code"]), ("aborted", 10))
        self.assertNotIn("kp_x", meta)

    def test_record_uses_host_read_window_and_skips_missed_slots(self):
        tags = ["X_ref", "X_pos", "Y_ref", "Y_pos"]
        self.plc.tags.update(dict.fromkeys(tags, 0))
        self.plc.tags["Y_ref"] = 16777217
        with patch("plate_pid_autotune.plc_record.time.perf_counter",
                   side_effect=[0, 0, 0, 0.25, 0.26, 0.30, 0.33]), \
             patch("plate_pid_autotune.plc_record.time.sleep") as sleep:
            self.assertEqual(record(self.plc, tags, self.out, 0.4, 0.1), 2)
            self.assertAlmostEqual(sleep.call_args.args[0], 0.04)
        with (self.out / "trial.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(rows[0]["y_setpoint"], "16777217")
        self.assertAlmostEqual(float(rows[0]["time_s"]), 0.125)
        self.assertAlmostEqual(float(rows[1]["read_start_s"]), 0.3)
        self.assertFalse(self.plc.writes)

    def test_bad_read_archives_interrupted_metadata(self):
        with self.assertRaisesRegex(ValueError, "Missing tag"):
            record(self.plc, ["a", "b", "c", "d"], self.out, 1, 0.1)
        meta = json.loads((self.out / "trial.json").read_text())
        self.assertEqual((meta["trial_outcome"], meta["sample_count"]), ("interrupted", 0))

    def test_interrupted_host_observations_have_analysis_flags(self):
        step(self.plc, 19, 2, None)
        self.plc.finish()
        fetch(self.plc, 19, self.out)
        meta = self.out / "trial.json"
        fields = json.loads(meta.read_text())
        fields.update(acquisition="host_poll", trial_outcome="interrupted")
        meta.write_text(json.dumps(fields))
        flags = load_trial(self.out / "trial.csv").quality_flags
        self.assertIn("pc_timed_tag_observations", flags)
        self.assertIn("incomplete_trial_exclude_from_comparisons", flags)

    def test_invalid_status(self):
        self.plc.tags["BNP_Status"] = [1, 0, 1, 0]
        with self.assertRaises(ValueError):
            status(self.plc)
