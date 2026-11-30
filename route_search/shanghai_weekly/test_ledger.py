import json
import unittest
from datetime import date, datetime
from ledger import CST, HERE, coverage, snapshot


class EvidenceTest(unittest.TestCase):
    def test_badly_aligned_dates_are_never_departure_observations(self):
        rows = list(coverage(json.loads((HERE/"evidence.json").read_text(encoding="utf-8"))))
        self.assertEqual(len({r["departure_week"] for r in rows}), 78)
        byweek = {r["departure_week"]:r for r in rows}
        self.assertEqual(byweek["2026-11-02"]["decision_cutoff"], "2026-10-19T10:00+08:00")
        self.assertIn("FR-20261102",byweek["2026-11-02"]["context_from_same_reporting_week"])
        self.assertIn("WARP-NOV",byweek["2026-11-23"]["source_reported_quote_capture_only"])
        self.assertTrue(all(r["target_buy_rate"] == "not_verified" for r in rows))
        self.assertFalse(any("GUSC-JUL" in r["context_from_same_reporting_week"] for r in rows))

    def test_seen_after_deadline_or_on_other_day(self):
        args=(date(2026,11,30),"https://example.org/offers","source_unavailable","HTTP unavailable",None)
        r=snapshot(*args,now=datetime(2026,11,30,10,1,tzinfo=CST))
        self.assertFalse(r["in_time_for_decision"]); self.assertEqual(r["planned_departure_week"],"2026-12-14")
        self.assertIsNone(r["quoted_departure_week"])
        with self.assertRaises(ValueError):
            snapshot(*args,now=datetime(2026,12,1,9,tzinfo=CST))


if __name__ == "__main__":
    unittest.main()
