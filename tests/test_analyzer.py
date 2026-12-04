"""Definition-based tests. All inputs are synthetic, never hardware evidence."""
import contextlib
import csv
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from plate_pid_autotune.cli import main
from plate_pid_autotune.export import export_report
from plate_pid_autotune.io import load_trial
from plate_pid_autotune.metrics import analyze_trial
from plate_pid_autotune.models import AnalysisConfig, Trial
from plate_pid_autotune.steps import detect_step

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data/examples/synthetic_x_step.csv"


def synthetic(position=None, time=None, direction=1, **optional):
    if position is None:
        position = [0, 0, 0, 0.5, 1, 1, 1]
    if time is None:
        time = list(range(len(position)))
    reference = [0, 0] + [direction] * (len(position) - 2)
    channels = {"time_s": np.array(time, dtype=float), "x_setpoint": np.array(reference, dtype=float),
                "x_position": direction * np.array(position, dtype=float)}
    channels.update({name: np.array(values, dtype=float) for name, values in optional.items()})
    return Trial(channels, {"source": "synthetic", "position_unit": "cm"})


class LoadingTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "trial.csv"

    def write(self, body, header="time_s,x_setpoint,x_position"):
        self.path.write_text(header + "\n" + body, encoding="utf-8")
        return self.path

    def test_loads_all_channels_and_synthetic_metadata(self):
        trial = load_trial(SAMPLE)
        self.assertEqual(len(trial.channels), 7)
        self.assertEqual(trial.metadata["source"], "synthetic")
        self.assertEqual(analyze_trial(trial)["source"], "synthetic")
        self.assertEqual(len(trial.input_sha256), 2)
        with self.assertRaises(ValueError):
            trial.channels["x_position"][0] = 2

    def test_missing_optional_channels_and_metadata(self):
        trial = load_trial(self.write("0,0,0\n1,0,0\n2,1,0\n3,1,1\n"))
        result = analyze_trial(trial)
        self.assertEqual(result["source"], "unknown")
        self.assertEqual(result["position_unit"], "unknown")
        self.assertIsNone(result["metrics"]["control_effort_x"])
        self.assertIsNone(result["metrics"]["cross_axis_y"])
        self.assertIn("source_unknown", result["quality_flags"])

    def test_required_and_malformed_data(self):
        cases = [
            ("time_s,x_position", "0,0\n", "Missing required"),
            ("time_s,x_setpoint,x_position", "0,0,\n", "Invalid numeric"),
            ("time_s,x_setpoint,x_position", "0,0,nan\n", "Non-finite"),
            ("time_s,x_setpoint,x_position", "0,0,inf\n", "Non-finite"),
            ("time_s,x_setpoint,x_position", "0,0,abc\n", "Invalid numeric"),
            ("time_s,x_setpoint,x_position", "0,0\n", "Wrong number"),
            ("time_s,x_setpoint,x_position", "0,0,0,4\n", "Wrong number"),
            ("time_s,x_setpoint,x_position", "0,0,0\n", "four samples"),
            ("time_s,x_setpoint,x_position,x_position", "0,0,0,0\n", "Duplicate"),
        ]
        for header, body, error in cases:
            with self.subTest(error=error, body=body), self.assertRaisesRegex(ValueError, error):
                load_trial(self.write(body, header))

    def test_nonmonotonic_and_negative_timestamps(self):
        for times in ([0, 1, 1, 3], [0, 2, 1, 3], [-1, 0, 1, 2]):
            with self.subTest(times=times), self.assertRaisesRegex(ValueError, "increasing"):
                load_trial(self.write("\n".join(f"{t},0,0" for t in times)))

    def test_incomplete_optional_channel_excluded_and_flagged(self):
        path = self.write("0,0,0,0\n1,0,0,\n2,1,0,0\n3,1,1,0\n", "time_s,x_setpoint,x_position,y_position")
        trial = load_trial(path)
        self.assertNotIn("y_position", trial.channels)
        self.assertIn("incomplete_optional_channel:y_position", trial.quality_flags)

    def test_invalid_optional_number_rejected(self):
        with self.assertRaisesRegex(ValueError, "y_servo_v"):
            load_trial(self.write("0,0,0,NaN\n", "time_s,x_setpoint,x_position,y_servo_v"))

    def test_metadata_validation(self):
        self.write("0,0,0\n1,0,0\n2,1,0\n3,1,1\n")
        invalid = [[], {"source": "real"}, {"active_axis": "y"}, {"position_unit": 42},
                   {"nominal_sample_period_s": 0}, {"kp_x": True}, {"kd_x": "0.06"},
                   {"x_servo_limits_v": [4, 1]}, {"x_servo_limits_v": [0]}, {"extra": float("nan")}]
        for metadata in invalid:
            with self.subTest(metadata=metadata):
                self.path.with_suffix(".json").write_text(json.dumps(metadata))
                with self.assertRaises(ValueError):
                    load_trial(self.path)

    def test_missing_explicit_metadata_is_error(self):
        with self.assertRaises(OSError):
            load_trial(SAMPLE, Path(self.folder.name) / "missing.json")

    def test_unrepresentable_numeric_metadata_has_validation_error(self):
        self.write("0,0,0\n1,0,0\n2,1,0\n3,1,1\n")
        self.path.with_suffix(".json").write_text(json.dumps({"kp_x": 10**400}))
        with self.assertRaisesRegex(ValueError, "finite number"):
            load_trial(self.path)


class MetricTests(unittest.TestCase):
    def test_settling_is_invariant_to_position_units(self):
        for scale in (1e-13, 1, 1e13):
            for direction in (1, -1):
                trial = synthetic([0, 0, 0, .5, .8, .8, .8], direction=direction)
                for channel in ("x_setpoint", "x_position"):
                    trial.channels[channel][:] *= scale
                with self.subTest(scale=scale, direction=direction):
                    metrics = analyze_trial(trial, AnalysisConfig(reference_tolerance=0))["metrics"]
                    self.assertEqual(metrics["settling_status"], "not_settled")
                    self.assertIsNone(metrics["settling_time_s"])

    def test_tiny_positive_and_negative_steps_keep_rise_direction(self):
        for direction in (1, -1):
            trial = synthetic(direction=direction)
            for channel in ("x_setpoint", "x_position"):
                trial.channels[channel][:] *= 1e-200
            with self.subTest(direction=direction):
                metrics = analyze_trial(trial, AnalysisConfig(reference_tolerance=0))["metrics"]
                self.assertAlmostEqual(metrics["rise_time_s"], 1.6)

    def test_small_time_scale_does_not_relax_required_settling_hold(self):
        trial = synthetic(time=[i * 1e-14 for i in range(7)])
        metrics = analyze_trial(trial, AnalysisConfig(minimum_settled_duration_s=1e-12))["metrics"]
        self.assertEqual(metrics["settling_status"], "insufficient_observation")
        self.assertIsNone(metrics["settling_time_s"])

    def test_floating_point_boundary_still_settles(self):
        metrics = analyze_trial(synthetic([0, 0, 0, .5, .98, 1.02, .98]))["metrics"]
        self.assertEqual(metrics["settling_time_s"], 2)

    def test_unrepresentable_final_window_has_validation_error(self):
        with self.assertRaisesRegex(ValueError, "window.*representable"):
            analyze_trial(synthetic(), AnalysisConfig(steady_state_window_s=1e-20))

    def test_overflowing_metric_has_validation_error(self):
        trial = synthetic(x_servo_v=[0, 0, 1e308, 1e308, 1e308, 1e308, 1e308])
        with self.assertRaisesRegex(ValueError, "numeric range"):
            analyze_trial(trial)

    def test_positive_and_negative_linear_response(self):
        for direction in (1, -1):
            with self.subTest(direction=direction):
                result = analyze_trial(synthetic(direction=direction))
                metrics = result["metrics"]
                self.assertEqual(result["step"]["amplitude"], direction)
                self.assertAlmostEqual(metrics["rise_time_s"], 1.6)
                self.assertAlmostEqual(metrics["rise_10_time_s"], 2.2)
                self.assertAlmostEqual(metrics["rise_90_time_s"], 3.8)
                self.assertAlmostEqual(metrics["iae"], 1)
                self.assertEqual(metrics["overshoot_percent"], 0)
                self.assertEqual(metrics["settling_time_s"], 2)
                self.assertEqual(metrics["steady_state_error"], 0)

    def test_overshoot_and_inverse_undershoot_both_directions(self):
        for direction in (1, -1):
            m = analyze_trial(synthetic([0, 0, -0.2, 0.5, 1.25, 1, 1], direction=direction))["metrics"]
            self.assertAlmostEqual(m["overshoot_percent"], 25)
            self.assertAlmostEqual(m["undershoot_percent"], 20)
            self.assertAlmostEqual(m["overshoot"], 0.25)

    def test_shifted_nonunit_step(self):
        trial = synthetic([0, 0, 0, .5, 1.2, 1, 1])
        trial.channels["x_setpoint"][:] = 5 + trial.channels["x_setpoint"] * 4
        trial.channels["x_position"][:] = 5 + trial.channels["x_position"] * 4
        result = analyze_trial(trial)
        self.assertEqual(result["step"]["amplitude"], 4)
        self.assertAlmostEqual(result["metrics"]["overshoot_percent"], 20)

    def test_settling_must_survive_later_excursion(self):
        m = analyze_trial(synthetic([0, 0, 0, 1, 1.1, 1, 1]))["metrics"]
        self.assertEqual(m["settling_time_s"], 3)

    def test_nonsettling_reports_null(self):
        result = analyze_trial(synthetic([0, 0, 0, 1.2, 0.8, 1.2, 0.8]))
        self.assertIsNone(result["metrics"]["settling_time_s"])
        self.assertEqual(result["metrics"]["settling_status"], "not_settled")
        self.assertIn("steady_state_estimate_not_entirely_settled", result["quality_flags"])

    def test_final_in_band_sample_does_not_prove_settling(self):
        result = analyze_trial(synthetic([0, 0, 0, .5, .8, .9, 1]))
        self.assertIsNone(result["metrics"]["settling_time_s"])
        self.assertEqual(result["metrics"]["settling_status"], "insufficient_observation")

    def test_settled_duration_and_absolute_band(self):
        trial = synthetic([0, 0, 0, 0.5, .97, .97, .97])
        self.assertIsNone(analyze_trial(trial)["metrics"]["settling_time_s"])
        config = AnalysisConfig(settling_absolute=.04, minimum_settled_duration_s=2)
        self.assertEqual(analyze_trial(trial, config)["metrics"]["settling_time_s"], 2)
        self.assertIsNone(analyze_trial(trial, AnalysisConfig(settling_absolute=.04,
                           minimum_settled_duration_s=3))["metrics"]["settling_time_s"])

    def test_irregular_timestamps_iae_and_time_weighted_final_error(self):
        trial = synthetic([0, 0, 0, .5, .8, .9, 1], time=[0, 1, 2, 3, 5, 6, 8])
        result = analyze_trial(trial, AnalysisConfig(steady_state_window_s=3))
        # IAE: .75*1 + .35*2 + .15*1 + .05*2 = 1.7
        self.assertAlmostEqual(result["metrics"]["iae"], 1.7)
        self.assertAlmostEqual(result["metrics"]["steady_state_error"], .25 / 3)
        self.assertIn("irregular_sampling", result["quality_flags"])

    def test_interpolated_tail_window_boundary(self):
        trial = synthetic([0, 0, 0, .5, .8, .9, 1], time=[0, 1, 2, 3, 5, 6, 8])
        m = analyze_trial(trial, AnalysisConfig(steady_state_window_s=1))["metrics"]
        self.assertAlmostEqual(m["steady_state_error"], .025)
        self.assertEqual(m["steady_state_window_start_s"], 7)

    def test_signed_error(self):
        for direction in (1, -1):
            m = analyze_trial(synthetic([0, 0, 0, .4, .8, .8, .8], direction=direction))["metrics"]
            self.assertAlmostEqual(m["steady_state_error"], .2 * direction)
            self.assertAlmostEqual(m["steady_state_absolute_error"], .2)

    def test_initial_error_is_reported_and_rise_uses_measured_baseline(self):
        result = analyze_trial(synthetic([.2, .2, .2, .6, 1, 1, 1]))
        self.assertAlmostEqual(result["metrics"]["initial_error"], -.2)
        self.assertAlmostEqual(result["metrics"]["rise_time_s"], 1.6)
        self.assertIn("initial_position_off_reference", result["quality_flags"])

    def test_unreached_and_censored_rise(self):
        for values, flag in (([0, 0, 0, .2, .3, .4, .5], "rise_threshold_not_reached"),
                             ([0, 0, .2, .5, 1, 1, 1], "rise_left_censored"),
                             ([2, 2, 2, 1.5, 1, 1, 1], "rise_unavailable_initial_position_beyond_target")):
            result = analyze_trial(synthetic(values))
            self.assertIsNone(result["metrics"]["rise_time_s"])
            self.assertIn(flag, result["quality_flags"])

    def test_gap_does_not_count_as_observed_settled_hold(self):
        result = analyze_trial(synthetic(time=[0, 1, 2, 3, 4, 5, 20]))
        self.assertIsNone(result["metrics"]["settling_time_s"])
        self.assertIn("sampling_gaps_metrics_are_estimates", result["quality_flags"])
        self.assertIn("settling_observation_restarted_after_gap", result["quality_flags"])

    def test_effort_removes_voltage_bias(self):
        result = analyze_trial(synthetic(x_servo_v=[3, 3, 4, 4, 3, 3, 3]))
        effort = result["metrics"]["control_effort_x"]
        self.assertEqual(effort["baseline_v"], 3)
        self.assertAlmostEqual(effort["integrated_squared_deviation_v2_s"], 1.5)
        self.assertAlmostEqual(effort["rms_deviation_v"], np.sqrt(1.5 / 4))
        self.assertIsNone(effort["at_or_beyond_limit_samples"])

    def test_explicit_baseline_and_saturation_limits(self):
        trial = synthetic(x_servo_v=[3, 3, 4, 4, 3, 3, 3], y_servo_v=[1] * 7)
        trial.metadata.update(x_servo_baseline_v=4, x_servo_limits_v=[2, 3.5])
        result = analyze_trial(trial)
        effort = result["metrics"]["control_effort_x"]
        self.assertEqual(effort["baseline_source"], "metadata")
        self.assertEqual(effort["outside_limit_samples"], 2)
        self.assertIn("servo_outside_limits:x", result["quality_flags"])
        self.assertEqual(result["metrics"]["control_effort_y"]["integrated_squared_deviation_v2_s"], 0)

    def test_cross_axis_disturbance_with_biased_baseline(self):
        result = analyze_trial(synthetic(y_position=[2, 2, 2, 3, 2, 2, 2], y_setpoint=[1] * 7))
        y = result["metrics"]["cross_axis_y"]
        self.assertEqual(y["baseline_tracking_error"], 1)
        self.assertEqual(y["pre_step_rms_tracking_error"], 1)
        self.assertEqual(y["peak_abs_tracking_error"], 2)
        self.assertEqual(y["peak_tracking_error_change"], 1)
        self.assertEqual(y["peak_motion_from_baseline"], 1)
        self.assertAlmostEqual(y["post_step_rms_tracking_error"], np.sqrt(7/4))
        self.assertAlmostEqual(y["rms_motion_from_baseline"], .5)

    def test_y_reference_optional_and_changed_reference_flagged(self):
        trial = synthetic(y_position=[0, 0, 0, 1, 0, 0, 0])
        result = analyze_trial(trial)
        self.assertIsNone(result["metrics"]["cross_axis_y"]["peak_abs_tracking_error"])
        self.assertEqual(result["metrics"]["cross_axis_y"]["peak_motion_from_baseline"], 1)
        self.assertIn("y_reference_missing", result["quality_flags"])
        trial.channels["y_setpoint"] = np.array([0, 0, 0, 1, 1, 1, 1])
        self.assertIn("y_reference_changed_coupling_confounded", analyze_trial(trial)["quality_flags"])

    def test_metadata_disagreement_flagged(self):
        trial = synthetic()
        trial.metadata.update(step_start_s=4, step_magnitude=2, nominal_sample_period_s=.5)
        flags = analyze_trial(trial)["quality_flags"]
        for flag in ("metadata_step_time_mismatch", "metadata_step_magnitude_mismatch", "nominal_sample_period_mismatch"):
            self.assertIn(flag, flags)

    def test_invalid_config(self):
        for kwargs in ({"settling_fraction": -1}, {"minimum_settled_duration_s": 0},
                       {"gap_factor": 1}, {"reference_tolerance": float("nan")},
                       {"steady_state_window_s": 0}, {"settling_fraction": 0}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                AnalysisConfig(**kwargs)


class StepTests(unittest.TestCase):
    def test_rejects_no_step_multiple_steps_and_ramp(self):
        for reference in ([0] * 7, [0, 0, 1, 1, 2, 2, 2], [0, 0, .2, .4, .6, .8, 1]):
            trial = synthetic()
            trial.channels["x_setpoint"][:] = reference
            with self.subTest(reference=reference), self.assertRaises(ValueError):
                detect_step(trial)

    def test_pre_and_post_step_samples_required(self):
        for reference in ([0, 1, 1, 1, 1, 1, 1], [0, 0, 0, 0, 0, 0, 1]):
            trial = synthetic()
            trial.channels["x_setpoint"][:] = reference
            with self.assertRaisesRegex(ValueError, "pre-step"):
                detect_step(trial)

    def test_reference_plateau_tolerance(self):
        trial = synthetic()
        trial.channels["x_setpoint"][3] += 1e-10
        self.assertEqual(detect_step(trial).index, 2)
        with self.assertRaises(ValueError):
            detect_step(trial, tolerance=0)


class ExportAndCliTests(unittest.TestCase):
    def test_csv_columns_stable_with_and_without_optional_channels(self):
        complete = analyze_trial(load_trial(SAMPLE))
        minimal = analyze_trial(synthetic())
        with tempfile.TemporaryDirectory() as directory:
            headers = []
            for index, report in enumerate((complete, minimal)):
                _, path = export_report(report, Path(directory) / str(index))
                with path.open(newline="") as stream:
                    headers.append(next(csv.reader(stream)))
            self.assertEqual(headers[0], headers[1])

    def test_plot_accepts_missing_y_and_servo_channels(self):
        from plate_pid_autotune.plots import plot_trial

        trial = synthetic()
        with tempfile.TemporaryDirectory() as directory:
            path = plot_trial(trial, analyze_trial(trial), Path(directory) / "minimal.png")
            self.assertTrue(path.read_bytes().startswith(b"\x89PNG"))

    def test_json_csv_nulls_and_source_round_trip(self):
        report = analyze_trial(synthetic([0, 0, 0, .4, .8, .8, .8]))
        with tempfile.TemporaryDirectory() as directory:
            json_path, csv_path = export_report(report, directory)
            self.assertEqual(json.loads(json_path.read_text()), report)
            with csv_path.open(newline="") as stream:
                row = next(csv.DictReader(stream))
            self.assertEqual(row["source"], "synthetic")
            self.assertEqual(row["metrics.settling_time_s"], "")
            self.assertEqual(row["schema_version"], "1.0")

    def test_cli_generates_plot_and_preserves_inputs(self):
        original = SAMPLE.read_bytes()
        with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main([str(SAMPLE), "--output-dir", directory]), 0)
            image = Path(directory) / "response.png"
            self.assertTrue(image.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertIn("SYNTHETIC", output.getvalue())
            self.assertEqual(SAMPLE.read_bytes(), original)

    def test_cli_minimal_channels_no_plot_and_friendly_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            trial = Path(directory) / "trial.csv"
            trial.write_text("time_s,x_setpoint,x_position\n0,0,0\n1,0,0\n2,1,0\n3,1,1\n")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main([str(trial), "--output-dir", str(Path(directory) / "out"), "--no-plot"]), 0)
            with contextlib.redirect_stderr(io.StringIO()) as error:
                self.assertEqual(main([str(trial), "--settling-fraction", "-1"]), 1)
            self.assertIn("Error:", error.getvalue())
            self.assertNotIn("Traceback", error.getvalue())

    def test_cli_refuses_to_overwrite_raw_csv_or_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "metrics.csv"
            source.write_bytes(SAMPLE.read_bytes())
            original = source.read_bytes()
            with contextlib.redirect_stderr(io.StringIO()) as error:
                self.assertEqual(main([str(source), "--output-dir", directory]), 1)
            self.assertIn("overwrite raw input", error.getvalue())
            self.assertEqual(source.read_bytes(), original)
            self.assertFalse((Path(directory) / "response.png").exists())
            metadata = Path(directory) / "metrics.json"
            metadata.write_text('{"source":"synthetic"}')
            with self.assertRaisesRegex(ValueError, "raw input"):
                export_report({}, directory, (metadata,))

    def test_export_refuses_hard_link_to_raw_input(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "raw.csv"
            source.write_bytes(SAMPLE.read_bytes())
            alias = Path(directory) / "metrics.csv"
            alias.hardlink_to(source)
            with self.assertRaisesRegex(ValueError, "raw input"):
                export_report({}, directory, (source,))
            self.assertEqual(source.read_bytes(), SAMPLE.read_bytes())

    def test_export_rejects_aliased_report_files_before_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            json_path = Path(directory) / "metrics.json"
            json_path.write_text("previous report")
            (Path(directory) / "metrics.csv").hardlink_to(json_path)
            with self.assertRaisesRegex(ValueError, "Output paths.*same file"):
                export_report(analyze_trial(synthetic()), directory)
            self.assertEqual(json_path.read_text(), "previous report")

    def test_cli_short_window_reports_error_before_creating_outputs(self):
        with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stderr(io.StringIO()) as error:
            self.assertEqual(main([str(SAMPLE), "--output-dir", directory,
                                   "--steady-state-window-s", "1e-20"]), 1)
            self.assertIn("window", error.getvalue())
            self.assertNotIn("Traceback", error.getvalue())
            self.assertFalse((Path(directory) / "metrics.json").exists())

    def test_generated_example_directions_and_nonsettling_status(self):
        results = {name: analyze_trial(load_trial(ROOT / f"data/examples/synthetic_{name}.csv"))
                   for name in ("positive", "negative", "nonsettling")}
        self.assertAlmostEqual(results["positive"]["metrics"]["overshoot_percent"],
                               results["negative"]["metrics"]["overshoot_percent"])
        self.assertAlmostEqual(results["positive"]["metrics"]["rise_time_s"],
                               results["negative"]["metrics"]["rise_time_s"])
        self.assertEqual(results["negative"]["metrics"]["settling_status"], "settled_within_record")
        self.assertEqual(results["nonsettling"]["metrics"]["settling_status"], "not_settled")
        self.assertIsNone(results["nonsettling"]["metrics"]["settling_time_s"])


if __name__ == "__main__":
    unittest.main()
