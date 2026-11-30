import json
import unittest
from datetime import date
from pathlib import Path
from score import score


class Evaluation(unittest.TestCase):
    def setUp(self):
        self.c = json.loads(Path(__file__).with_name("2026-11-10.json").read_text("utf-8"))
        self.a = dict(series=self.c["series"], period="2026-11", published="2026-12-07",
                      url="https://www.worldacd.com/test-fixture", today=date(2026, 12, 8))

    def test_exact_thresholds_are_flat(self):
        for n, label in [("6.5994", "flat"), ("6.3406", "flat"), ("6.60", "up"), ("6.34", "down")]:
            self.assertEqual(score(self.c, **self.a, amount=n)["actual_direction"], label)

    def test_reject_mismatches(self):
        for override in [dict(period="2026-12"), dict(series="HKG"), dict(published="2026-11-20"),
                         dict(published="2026-12-10"), dict(amount="NaN"), dict(url="https://example.org/a")]:
            with self.assertRaises(ValueError):
                score(self.c, **(dict(self.a, amount="6.50") | override))
