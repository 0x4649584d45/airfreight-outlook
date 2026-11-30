"""Deterministic synthetic test fixtures; research.run consumes only source data."""
import datetime as dt
import unittest
import io
from unittest.mock import Mock
import numpy as np
from research.run import available, capacity_inputs, comparison, features, idx, label, lunar_inputs, month_end, quantile80, run, strategies
from research.composition import monthly_signals, study
from research.bridge import experiment


class ResearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base=idx("2015-01")
        cls.m={cls.base+i:{"cost_usd_kg":2+.1*(i%12)+.003*i,"air_weight_kg":1000+i}
               for i in range(100)}
        cls.e={cls.base+i:{"jet_usd_gal":1.2+.01*i} for i in range(100)}

    def test_feature_vintages(self):
        o=self.base+50
        f=features(self.m,self.e,o,1)
        self.assertEqual(f[2],self.m[o-2]["cost_usd_kg"])
        # Future and unreleased observations cannot alter the historical feature vector.
        altered={k:(v if k<=o-2 else {"cost_usd_kg":999,"air_weight_kg":999}) for k,v in self.m.items()}
        ext={k:(v if k<=o-1 else {"jet_usd_gal":999}) for k,v in self.e.items()}
        f2=features(altered,ext,o,1)
        np.testing.assert_equal(f[1],f2[1])
        self.assertEqual(f[3],self.m[o+1-12]["cost_usd_kg"])

    def test_release_day_and_finite_sample_interval(self):
        o=idx("2020-01")
        row={"release_date":"2020-03-06"}
        self.assertFalse(available(row,"market",o,dt.date(2020,3,5)))
        self.assertTrue(available(row,"market",o,dt.date(2020,3,6)))
        self.assertEqual(quantile80(range(1,11)),9)

    def test_capacity_obeys_five_month_delay_and_real_year_pairs(self):
        o=self.base+24
        data={i:{"freighter_payload_kg":(i-self.base)*100,"offered_seats":2000,"freighter_departures":3}
              for i in range(self.base,o+1)}
        values=capacity_inputs(data,o,month_end(o))
        self.assertAlmostEqual(values[0],np.log1p(1900))
        self.assertAlmostEqual(values[1],np.log1p(1900)-np.log1p(700))
        del data[o-17]
        self.assertTrue(np.isnan(capacity_inputs(data,o,month_end(o))[1]))

    def test_lunar_windows_span_month_and_leap_day(self):
        holidays={2024:dt.date(2024,2,10)}
        self.assertEqual(lunar_inputs(holidays,idx("2024-01")),[5/31,0])
        self.assertEqual(lunar_inputs(holidays,idx("2024-02")),[9/29,7/29])

    def test_fixed_basket_isolates_mix(self):
        start=idx("2020-01")
        path=Mock()
        lines=["month,hs2,air_charges_usd,air_weight_kg"]
        for t in [*range(start-17,start-5),start]:
            for code,price,weight in [("01",1,1),("02",3,3 if t==start else 1)]:
                lines.append(f"{label(t)},{code},{price*weight},{weight}")
        path.open.return_value=io.StringIO("\n".join(lines))
        row=study(path,"2020-01","2020-01")["rows"][0]
        self.assertEqual((row["actual"],row["fixed"],row["mix_gap_usd_kg"]),(2.5,2,.5))
        path.open.return_value=io.StringIO("\n".join(lines))
        signals=monthly_signals(path)
        self.assertAlmostEqual(signals[start][0],.625)
        self.assertAlmostEqual(signals[start][-1],.5)

    def test_holdout_selection_and_strategy(self):
        r=run(self.m,self.e,month_end(self.base+101))
        for metric in r["metrics"]:
            self.assertEqual(metric["n"],24)
        for selection in r["selection"]:
            self.assertLess(idx(selection["end"])+2,idx(r["holdout_start"])-3)
        for p in r["forecast"]:
            self.assertEqual(idx(p["target"])-idx(p["origin"]),p["horizon"])
            self.assertEqual(idx(p["latest_visible_month"])+2,idx(p["origin"]))
            self.assertLessEqual(p["lower80"],p["prediction"])
            self.assertGreaterEqual(p["upper80"],p["prediction"])
        self.assertEqual([p["target"] for p in r["forecast"][:3]],
                         [p["target"] for p in r["previous_forecast"][1:]])
        self.assertEqual(r["previous_forecast"][0]["horizon"],0)
        self.assertEqual(idx(r["previous_forecast"][0]["target"])+1,idx(r["forecast"][0]["target"]))
        costs=strategies(r,self.m)
        self.assertEqual(costs[0]["mean_lock_share"],0)
        self.assertAlmostEqual(costs[0]["mean_cost_usd_kg"],np.mean([v["cost_usd_kg"] for k,v in self.m.items() if k>=idx(r["holdout_start"])]))
        self.assertEqual(costs[1]["mean_lock_share"],.5)

    def test_comparison_uses_consecutive_paired_changes(self):
        ext={i:{"asia_inbound_index":2*r["cost_usd_kg"]} for i,r in self.m.items()}
        del ext[self.base+20]
        r=comparison(self.m,ext,month_end(self.base+101))
        self.assertEqual(r["n"],97)
        self.assertAlmostEqual(r["pearson"],1)
        self.assertAlmostEqual(r["spearman"],1)

    def test_holdout_observations_cannot_change_prior_fit_or_model_choice(self):
        horizon_end=month_end(self.base+101)
        r=run(self.m,{},horizon_end)
        cut=idx(r["holdout_start"])
        changed={k:({**v,"cost_usd_kg":v["cost_usd_kg"]*2} if k>=cut else v)
                 for k,v in self.m.items()}
        after=run(changed,{},horizon_end)
        self.assertEqual(r["selection"],after["selection"])
        self.assertEqual(r["selected_models"],after["selected_models"])
        keys=("model","target","prediction","lower80","upper80")
        def early(results):
            return [[p[k] for k in keys] for p in results["predictions"] if idx(p["origin"])<cut+2]
        self.assertEqual(early(r),early(after))

    def test_bridge_replays_archive_embargo_for_models_and_calibration(self):
        m={self.base+i:{"cost_usd_kg":3+i*.003+(i%12)*.02} for i in range(122)}
        e={self.base+i:{"jet_usd_gal":2+i*.001,"cny_per_usd":6+i*.001,"asia_inbound_index":90+i*.1}
           for i in range(-16,144)}
        r=experiment(m,e,month_end(self.base+142))
        self.assertEqual(r["archive_age_months"],21)
        self.assertEqual(len(r["predictions"]),4*4*24)
        self.assertTrue(all(idx(p["origin"])-idx(p["latest_visible_month"])==21 for p in r["predictions"]))
        self.assertTrue(all(p["calibration_n"]>=8 for p in r["predictions"]))
        self.assertIn("jet_usd_gal_log_level",r["forecast"][0]["outside_training_range"])

if __name__=="__main__":
    unittest.main()
