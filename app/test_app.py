import json
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import server


class DatesAndScope(unittest.TestCase):
    def test_magnitude_forecast_uses_only_mature_matching_lane_and_own_issue_date(self):
        h = server.read_json(server.HKG)
        a = server.read_json(server.MAGNITUDE)
        present = date(2027,1,18)
        r = dict(status="resolved", receipt=server.score(h,a["series"],"2026-12","7.40",
                 "2027-01-18","https://www.worldacd.com/fixture.pdf",present))
        self.assertIsNone(server.magnitude_observation(a, r, date(2026,11,29)))
        self.assertIsNone(server.magnitude_observation(a, r, date(2027,1,17))["realized"])
        for replacement in (dict(series="BAI34"), dict(period="2026-11")):
            self.assertIsNone(server.magnitude_observation(a, r | {"receipt":r["receipt"] | replacement},
                                                          present)["realized"])
        actual = server.magnitude_observation(a, r, present)["realized"]
        self.assertEqual((actual["error"],actual["absolute_error"],actual["benchmark_absolute_error"]),
                         (-0.04,0.04,0.25))

    def test_no_decision_before_issuance_and_no_made_up_resolution(self):
        h = server.read_json(server.HKG)
        self.assertIsNone(server.observation(h, date(2026, 11, 22)))
        active = server.observation(h, date(2026, 11, 23))
        self.assertEqual(active["record"]["baseline_period"], "2026-10")
        self.assertEqual(active["record"]["target_period"], "2026-12")
        with TemporaryDirectory() as tmp, patch.object(server, "ROOT", Path(tmp)):
            self.assertEqual(server.observation(h, date(2027, 1, 1))["status"], "awaiting_actual")

    def test_receipt_bound_to_series_issue_and_available_date(self):
        h = server.read_json(server.HKG)
        with TemporaryDirectory() as tmp, patch.object(server, "ROOT", Path(tmp)):
            folder = Path(tmp) / "outlook/receipts"
            folder.mkdir(parents=True)
            path = folder / (h["id"] + ".json")
            r = server.score(h, h["series"], h["target_period"], "7.50", "2027-01-15",
                             "https://www.worldacd.com/fixture.pdf", date(2027, 1, 15))
            path.write_text(json.dumps(r), encoding="utf-8")
            self.assertEqual(server.observation(h, date(2027, 1, 14))["status"], "awaiting_actual")
            self.assertEqual(server.observation(h, date(2027, 1, 15))["status"], "resolved")
            path.write_text(json.dumps(r | {"series": "BAI34"}), encoding="utf-8")
            self.assertEqual(server.observation(h, date(2027, 1, 15))["status"], "awaiting_actual")
            path.write_text("{broken", encoding="utf-8")
            invalid = server.observation(h, date(2027, 1, 15))
            self.assertTrue(invalid["receipt_warning"])
            self.assertIsNone(invalid["receipt"])
