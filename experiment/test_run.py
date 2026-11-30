"""Behavioral checks for time cutoff, forward horizon, data gaps and denominators."""
import copy
import datetime as dt
import importlib.util
import json
import unittest
from pathlib import Path

PATH = Path(__file__).with_name("run.py")
SPEC = importlib.util.spec_from_file_location("direction_experiment", PATH)
run = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(run)


class ForwardDirectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.series = run.load()
        cls.contract = json.loads((PATH.parent / "CONTRACT.json").read_text(encoding="utf-8"))
        cls.result = run.experiment(cls.series, cls.contract)

    def test_thresholds_are_inclusive_for_flat(self):
        self.assertEqual([run.direction(x) for x in (-2.001, -2, 0, 2, 2.001)],
                         ["down", "flat", "flat", "flat", "up"])

    def test_next_calendar_month_and_actual_published_base(self):
        row = run.forecast(self.series, dt.date(2024, 9, 10))
        self.assertEqual(row["target_month"], "2024-10")
        self.assertEqual(row["base_month"], "2024-07")
        self.assertEqual(row["base_index"], 186.9)
        self.assertEqual(row["calendar_gap"], 3)
        self.assertGreater(row["target_month"], row["issue_date"][:7])

    def test_same_day_us_release_excluded_from_shanghai_morning(self):
        series = copy.deepcopy(self.series)
        observation = run.idx("2026-10")
        series[observation] = dict(value=999, release=dt.date(2026, 11, 10),
            source="synthetic", vintage="synthetic", availability="test")
        self.assertNotIn(observation, run.visible(series, dt.date(2026, 11, 10)))
        self.assertIn(observation, run.visible(series, dt.date(2026, 11, 11)))

    def test_unreleased_values_cannot_change_forecast(self):
        issue = dt.date(2024, 9, 10)
        changed = copy.deepcopy(self.series)
        for row in changed.values():
            if row["release"] >= issue:
                row["value"] *= 123
        self.assertEqual(run.forecast(self.series, issue), run.forecast(changed, issue))

    def test_test_outcomes_cannot_change_model_selection(self):
        changed = copy.deepcopy(self.series)
        for i, row in changed.items():
            if i >= run.idx("2024-10"):
                row["value"] *= 2.0 if i % 2 else 0.5
        changed_result = run.experiment(changed, self.contract)
        self.assertEqual(self.result["selection_scores"], changed_result["selection_scores"])
        self.assertEqual(self.result["selected_model"], changed_result["selected_model"])

    def test_actual_denominator_and_common_test_months(self):
        test = self.result["test"]
        self.assertEqual(test["planned_n"], 24)
        self.assertEqual(test["actual_n"], 23)
        self.assertEqual(test["missing_target_months"], ["2025-10"])
        for score in test["scores"].values():
            self.assertEqual(score["n"], 23)
            self.assertEqual(sum(score["actual_class_counts"].values()), 23)
            self.assertEqual(sum(sum(row.values()) for row in score["confusion_rows_actual_columns_predicted"].values()), 23)

    def test_revisions_are_identified_and_sensitivity_is_common(self):
        self.assertEqual(self.series[run.idx("2025-12")]["vintage"], "prior_month_archived_revision")
        december = next(r for r in self.result["test"]["predictions"] if r["target_month"] == "2025-12")
        self.assertEqual(december["actual_release_date"], "2026-03-05")
        for score in self.result["test"]["sensitivity_excluding_december_2025"].values():
            self.assertEqual(score["n"], 22)

    def test_target_not_interpolated_and_base_gap_can_expand(self):
        self.assertNotIn(run.idx("2025-10"), self.series)
        row = run.forecast(self.series, dt.date(2026, 1, 10))
        self.assertEqual(row["target_month"], "2026-02")
        self.assertEqual(row["base_month"], "2025-09")
        self.assertEqual(row["calendar_gap"], 5)

    def test_empirical_interval_uses_only_matured_errors(self):
        history = run.replay(self.series, dt.date(2026, 11, 10))
        row = next(r for r in history if r["issue_date"] == "2024-09-10")
        base_interval = run.interval(row, history, "momentum")
        changed = copy.deepcopy(history)
        for old in changed:
            if not run.matured(old, dt.date(2024, 9, 10)):
                old["actual_change_pct"] = 99999
        self.assertEqual(base_interval, run.interval(row, changed, "momentum"))

    def test_output_is_byte_reproducible(self):
        first = json.dumps(self.result, sort_keys=True, allow_nan=False)
        second = json.dumps(run.experiment(self.series, self.contract), sort_keys=True, allow_nan=False)
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
