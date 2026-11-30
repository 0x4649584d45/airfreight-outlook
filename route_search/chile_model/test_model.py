import dataclasses
import json
import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from model import HERE, cutoff, features, fit_predict, load, run, solve
from score import receipt


class TimingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=load(HERE.parent/'chile'/'monthly.csv')

    def test_same_day_and_future_prices_or_mix_do_not_enter_prediction(self):
        target='2026-09'; boundary=cutoff(target)
        m='2026-07'
        late=[dataclasses.replace(r, known=boundary) if r.month==m else r for r in self.rows]
        changed=[dataclasses.replace(r, value=1e6,kg_per_declaration=1e9,largest_freight_share=1.)
                 if r.known>=boundary else r for r in late]
        left=fit_predict(late,target); right=fit_predict(changed,target)
        self.assertNotIn(m,left['mean3_months']);self.assertEqual(left,right)

    def test_training_features_also_use_original_cutoff(self):
        early='2025-04'; target='2026-09'
        latest=features(self.rows,early)[-1][-1]
        afterwards=[dataclasses.replace(r,known=date(2025,5,1)) if r==latest else r for r in self.rows]
        self.assertNotEqual(features(self.rows,early)[0],features(afterwards,early)[0])
        a,b=fit_predict(self.rows,target),fit_predict(afterwards,target)
        self.assertEqual(a['mean3_months'],b['mean3_months'])
        self.assertNotEqual(a['ridge_fit']['standardized_coefficients'],b['ridge_fit']['standardized_coefficients'])

    def test_linear_solver_known_result(self):
        actual=solve([[2.,1.],[1.,3.]],[5.,5.])
        self.assertAlmostEqual(actual[0],2.);self.assertAlmostEqual(actual[1],1.)

    def test_score_waits_for_release_and_uses_the_frozen_price(self):
        target='2026-09'; actual=next(r for r in self.rows if r.month==target)
        record=fit_predict(self.rows,target); inp=HERE.parent/'chile'/'monthly.csv'
        with TemporaryDirectory() as tmp:
            cap=Path(tmp)/'forecast.json';cap.write_text(json.dumps(record),encoding='utf8')
            self.assertEqual(receipt(cap,inp,actual.known)['status'],'pending')
            scored=receipt(cap,inp,actual.known+timedelta(days=1))
        self.assertEqual(scored['status'],'scored')
        self.assertEqual(scored['actual_archive_sha256'],actual.digest)
        self.assertAlmostEqual(scored['absolute_errors']['mean3'],abs(record['prices']['mean3']-actual.value))

    def test_earlier_target_cannot_select_on_not_yet_released_actuals(self):
        with TemporaryDirectory() as tmp:
            out=Path(tmp)/'out'
            with self.assertRaisesRegex(ValueError,'selection-window actuals not yet released'):
                run(HERE.parent/'chile'/'monthly.csv',out,'2026-10')
            self.assertFalse(out.exists())


if __name__=='__main__':unittest.main()
