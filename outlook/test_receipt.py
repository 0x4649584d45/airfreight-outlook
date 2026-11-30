import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from score import ROOT, ISSUES, score, write_receipt


class HongKongCall(unittest.TestCase):
    def test_actual_and_comparator_from_same_target(self):
        c = json.loads((ROOT / ISSUES["hk-2026-12"]).read_text("utf-8"))
        args = dict(series=c["series"], period="2026-12", published="2027-01-20",
                    url="https://www.worldacd.com/test-fixture.pdf", today=date(2027, 1, 21))
        for amount, label, hit, baseline_hit in [
                ("7.30", "up", True, False), ("7.29", "flat", False, True),
                ("7.00", "down", False, False)]:
            r = score(c, **args, amount=amount)
            self.assertEqual((r["actual_direction"], r["hit"], r["reference_hit"]),
                             (label, hit, baseline_hit))
        with self.assertRaises(ValueError):
            score(c, **(args | {"series": "China to USA"}), amount="7.30")
        with self.assertRaises(ValueError):
            score(c, **(args | {"published": "2026-12-31"}), amount="7.30")

    def test_receipt_preserves_first_observation(self):
        with tempfile.TemporaryDirectory() as temp:
            p = write_receipt({"id": "fixture", "hit": False}, Path(temp))
            with self.assertRaises(FileExistsError):
                write_receipt({"id": "fixture", "hit": True}, Path(temp))
            self.assertFalse(json.loads(p.read_text("utf-8"))["hit"])
