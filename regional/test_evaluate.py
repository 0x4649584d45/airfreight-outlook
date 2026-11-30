import unittest
import evaluate as ev


class RegionalAudit(unittest.TestCase):
    def setUp(self):
        self.rows = ev.read()

    def test_forecast_uses_source_vintage_without_future_observations(self):
        current, reason = ev.simulate(self.rows, "2026-12")
        self.assertIsNone(reason)
        self.assertEqual(current["predictions"]["half"], 220.4)
        self.assertEqual(current["prior"], 203.3)
        altered = {**self.rows, "2026-12": dict(initial="999", date_published="2027-01-17")}
        self.assertEqual(ev.simulate(altered, "2026-12")[0], current)
        earlier, why = ev.simulate(self.rows, "2025-11")
        self.assertIsNone(earlier)
        self.assertTrue(why)

    def test_common_months_missing_first_reading(self):
        report = ev.build(self.rows)
        self.assertEqual(len(report["months"]) + len(report["gaps"]), 25)
        self.assertNotIn("2025-12", [k["target"] for k in report["months"]])
        for month in report["months"]:
            self.assertEqual(set(month["predictions"]), set(ev.RULES))
            self.assertGreater(month["actual_date"], month["decision_cutoff"])
