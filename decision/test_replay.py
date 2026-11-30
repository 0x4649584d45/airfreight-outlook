import copy
import json
import unittest
from pathlib import Path

from replay import evaluate, generate, lock_plan, unit_cost, validate

ROOT = Path(__file__).resolve().parent


class DecisionReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads((ROOT/"inputs.json").read_bytes())["observations"]
        cls.j = generate()

    def test_information_cutoff_rejects_unreleased_inputs(self):
        for k,v in (("base_release","2023-03-01"),("actual_release","2023-02-28"),
                    ("origin_as_of","2023-02-01"),("target","2023-04")):
            rows = copy.deepcopy(self.rows)
            rows[0][k] = v
            with self.assertRaises(ValueError):
                validate(rows)

    def test_unseen_target_cannot_change_action(self):
        perturbed = copy.deepcopy(self.rows)
        for r in perturbed:
            r["actual"] *= 3
        a,b = [evaluate(rows,"committed",1)["months"] for rows in (self.rows,perturbed)]
        self.assertEqual([(r["lock_quote"],r["signal_share"]) for r in a],
                         [(r["lock_quote"],r["signal_share"]) for r in b])
        self.assertNotEqual(a[0]["costs"]["signal"],b[0]["costs"]["signal"])

    def test_take_or_pay_and_denominator(self):
        self.assertAlmostEqual(unit_cost(.75, 4, 3, .6), 3/.6)
        self.assertAlmostEqual(unit_cost(.25, 4, 3, .6), (1+.35*3)/.6)
        self.assertAlmostEqual(unit_cost(0, 4, 3, .6), 3)
        quote,shares = lock_plan(4,4.12,3)
        self.assertAlmostEqual(quote,4.12)
        self.assertEqual(shares["signal"], .25)

    def test_archived_cost_comparison_reproduces_original(self):
        s = self.j["scenarios"][0]
        self.assertEqual(s["value"]["fee_ceiling_vs_best_simple"],0)
        self.assertAlmostEqual(s["value"]["vs_spot_mean"],-0.0259479231529376)
        self.assertAlmostEqual(s["value"]["vs_spot_tail"],0.0496716187818329)
        self.assertEqual(next(k["tail_months"] for k in s["strategies"] if k["id"]=="spot"),
                         ["2024-02","2024-09","2024-12"])
        self.assertEqual(s["risk_preferences"][1]["best_strategy"],"signal")
        self.assertTrue(all(r["best_strategy"]=="spot"
                            for r in self.j["scenarios"][1]["risk_preferences"]))

    def test_reproduction_and_shared_prices(self):
        a,b = [s["months"] for s in self.j["scenarios"]]
        keys = ("origin_as_of","target","forecast","actual","lock_quote","signal_share")
        self.assertEqual([[r[k] for k in keys] for r in a],[[r[k] for k in keys] for r in b])
        self.assertEqual(self.j,json.loads((ROOT/"result.json").read_bytes()))


if __name__ == "__main__":
    unittest.main()
