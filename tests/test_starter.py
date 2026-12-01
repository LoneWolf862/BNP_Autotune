"""Smoke tests for the intentionally limited starter CLI."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from plate_pid_autotune.__main__ import load_rows, summary

SAMPLE = Path(__file__).resolve().parents[1] / "data/examples/synthetic_x_step.csv"


class StarterTests(unittest.TestCase):
    def test_can_inspect_synthetic_step(self):
        result = summary(load_rows(str(SAMPLE)))
        self.assertAlmostEqual(result["step_time_s"], 0.2)
        self.assertAlmostEqual(result["step_amplitude"], 1.0)
        self.assertAlmostEqual(result["final_sample_error"], 0.0)

    def test_rejects_nonstep(self):
        rows = load_rows(str(SAMPLE))
        for record in rows:
            record["x_setpoint"] = 0.0
        with self.assertRaisesRegex(ValueError, "No nonzero"):
            summary(rows)


if __name__ == "__main__":
    unittest.main()
