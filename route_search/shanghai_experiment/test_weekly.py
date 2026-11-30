import csv
import importlib.util
import math
import sys
import tempfile
import unittest
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

# Works both from this directory and under repository-level unittest discovery.
_spec=importlib.util.spec_from_file_location('pvg_weekly_core',Path(__file__).with_name('weekly.py'))
m=importlib.util.module_from_spec(_spec);sys.modules[_spec.name]=m;_spec.loader.exec_module(m)


def market(n=91, kind=m.TYPES[1]):
    start=date(2023,5,1);q={};f={s:{} for s in m.FACTORS}
    for i in range(n):
        w=start+i*m.W
        known=m.cut(w) if kind==m.TYPES[1] else m.cut(w+m.W)
        q[w]=[m.Quote(w,known,38+3*math.sin(i/3)+i*.025,'a'*64,10000 if kind==m.TYPES[1] else None)]
        f[m.FACTORS[0]][w]=[(m.cut(w+m.W),1+i*.02)]
        f[m.FACTORS[1]][w]=[(m.cut(start-50*m.W),float(i%3))]
    return m.Experiment(q,('qa-only',kind),f),start


class WeeklyTests(unittest.TestCase):
    def test_registered_area_is_forward_only(self):
        d=date(2026,12,7);p=m.BASE/'registered'/'forecast-20261207.json'
        self.assertEqual(m.output_path('freeze',None,d),p.resolve())
        with self.assertRaisesRegex(ValueError,'real freeze'):m.output_path('replay',p)
        with self.assertRaisesRegex(ValueError,'real freeze'):m.output_path('freeze',p,d+m.W)
        with tempfile.TemporaryDirectory() as td:
            new=Path(td)/'new-folder'/'forecast.json';m.export_new(new,{'test':True});self.assertTrue(new.is_file())

    def test_fixed_penalty_matches_hand_solution(self):
        # Standardized x = -1,+1, so X'X = 2I and X'y=(1,1);
        # ridge alpha=8 gives (0.1,0.1) and a prediction of 0.2 at x=2.
        self.assertAlmostEqual(m.ridge([((0.,),0.),((2.,),1.)],(2.,)),.2)

    def test_empty_and_gate(self):
        d=date(2026,12,7);at=m.cut(d)
        a=m.Experiment({},(None,None),m.load_factors(None)).replay(at)
        self.assertEqual((a['target_start'],a['target_end']),('2026-12-21','2026-12-27'))
        self.assertEqual(a['eligible_price_weeks'],0);self.assertNotIn('predictions',a)
        self.assertIsNone(a['point_cny_per_chargeable_kg'])
        before=m.Experiment({},(None,None),m.load_factors(None)).replay(at-timedelta(seconds=1))
        self.assertEqual(before['target_start'],'2026-12-14')
        e,s=market(79);partial=e.replay(m.cut(s+78*m.W));self.assertLess(partial['common_scored_weeks'],26)
        self.assertNotIn('metrics',partial)
        with self.assertRaisesRegex(ValueError,'gate'):m.freeze(e,s+78*m.W,m.cut(s+78*m.W))

    def test_holdout_metrics_and_paired_inputs(self):
        e,s=market();d=s+87*m.W;a=e.replay(m.cut(d))
        self.assertEqual(a['status'],'ready');self.assertEqual(len(a['folds']),26)
        self.assertEqual(a['metrics']['ridge_fuel_holidays']['n'],26)
        self.assertEqual(a['metrics']['ridge_plus_capacity']['n'],0)
        self.assertEqual(a['paired_factor_contrasts']['ridge_holidays_vs_ridge_price']['n'],26)
        for fold in a['folds']:
            self.assertGreaterEqual(fold['training_weeks']['ridge_price'],52)
            self.assertGreater(m.moment(fold['actual_first_available']),m.moment(fold['decision_at']))
        es=[abs(r['actual']-r['base']) for r in a['folds']]
        self.assertAlmostEqual(a['metrics']['last']['mae'],sum(es)/26)

    def test_after_cutoff_prices_calendar_and_jet_cannot_change_estimate(self):
        e,s=market();d=s+85*m.W;target=d+2*m.W
        e2,_=market();late=m.cut(d)+timedelta(seconds=1)
        e2.q[d].append(replace(e2.q[d][0],known=late,price=999))
        e2.q[target]=[replace(e2.q[target][0],price=777)]
        e2.f[m.FACTORS[0]][d-m.W].append((late,999))
        e2.f[m.FACTORS[1]][target].append((late,7))
        self.assertEqual(e.predict(target),e2.predict(target))
        del e2.f[m.FACTORS[0]][d-5*m.W]
        fresh=m.Experiment(e2.q,e2.series,e2.f)
        self.assertNotIn('ridge_fuel',fresh.predict(target)[0])
        del fresh.q[d];del fresh.q[d-m.W];del fresh.q[d-2*m.W]
        self.assertIsNone(m.information(fresh.q,fresh.f,target))

    def test_published_revision_does_not_replace_scored_initial(self):
        e,s=market(kind=m.TYPES[0]);d=s+86*m.W;f=m.freeze(e,d,m.cut(d)+timedelta(minutes=10));w=d+2*m.W
        self.assertEqual(f['registration_delay_seconds'],600)
        self.assertEqual(f['timing'],'recorded_after_cutoff_before_target')
        orig=e.q[w][0];e.q[w].append(replace(orig,known=orig.known+timedelta(days=1),price=100))
        self.assertEqual(m.score(f,e,orig.known-timedelta(minutes=1))['status'],'pending')
        self.assertEqual(m.score(f,e,orig.known+timedelta(days=2))['actual'],orig.price)
        with self.assertRaisesRegex(ValueError,'real Monday'):m.freeze(e,d,m.cut(d)+timedelta(days=1))
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'receipt.json';m.export_new(path,f)
            with self.assertRaises(FileExistsError):m.export_new(path,{'price':1})

    def test_forward_lock_specificity(self):
        e,s=market();d=s+87*m.W;at=m.cut(d);base=e.replay(at)
        w=date.fromisoformat(base['folds'][-1]['target_week']);decision=m.cut(w-2*m.W)
        q=m.Quote(w,decision-timedelta(hours=1),25,'b'*64,10000,decision+timedelta(minutes=1))
        e.locks={w:[q]};out=e.costs(base['folds'])
        self.assertEqual(out['matched_firm_offers'],1)
        self.assertAlmostEqual(out['rows'][0]['scenario_cost_minus_wait_cny']['last'],(25-e.q[w][0].price)*10000)
        for bad in (replace(q,kg=500),replace(q,known=decision+timedelta(seconds=1)),replace(q,until=decision-timedelta(seconds=1))):
            e.locks={w:[bad]};self.assertEqual(e.costs(base['folds'])['matched_firm_offers'],0)
        e.locks={w:[q]};e.q[w][0]=replace(e.q[w][0],known=m.cut(w)+timedelta(days=3))
        self.assertEqual(e.costs(base['folds'])['matched_firm_offers'],0)

    def test_reject_wrong_role_measures_and_undated_facts(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'p.csv'; header=(m.BASE/'prices.csv').read_text().strip().split(',')
            row=dict(series_id='a',departure_week='2026-11-30',available_at='2026-11-30T10:00:00+08:00',
                     cny_per_chargeable_kg='40',spec_id=m.SPEC,buyer_role='freight_forwarder',price_type=m.TYPES[1],
                     source_url='https://qa.invalid/evidence',evidence_sha256='a'*64,rights_ref='QA fixture',firm_kg='10000',valid_until='2026-12-04T12:00:00+08:00')
            for change in ({'buyer_role':'shipper'},{'price_type':'retail_offer'},{'available_at':'2026-11-30'},
                           {'price_type':m.TYPES[0],'firm_kg':''},{'rights_ref':''}):
                with p.open('w',newline='') as f:
                    w=csv.DictWriter(f,fieldnames=header);w.writeheader();w.writerow({**row,**change})
                with self.assertRaises(ValueError):m.load_quotes(p)

    def test_firm_spot_is_the_actual_monday_quote_not_a_later_listing(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'prices.csv';head=(m.BASE/'prices.csv').read_text().strip().split(',')
            base=dict(series_id='test',departure_week='2026-12-07',available_at='2026-12-07T09:30:00+08:00',
                      cny_per_chargeable_kg='40',spec_id=m.SPEC,buyer_role='freight_forwarder',price_type=m.TYPES[1],
                      source_url='https://qa.invalid/offer',evidence_sha256='a'*64,rights_ref='testing only',
                      firm_kg='10000',valid_until='2026-12-11T12:00:00+08:00')
            def read(*rows):
                with path.open('w',newline='') as f:
                    writer=csv.DictWriter(f,fieldnames=head);writer.writeheader();writer.writerows(rows)
                return m.load_quotes(path)
            q=read(base)[0][date(2026,12,7)][0]
            self.assertEqual(q.offered_at.hour,9);self.assertEqual(q.known,m.cut(q.week))
            for change in ({'available_at':'2026-12-11T09:00:00+08:00'},{'valid_until':'2026-12-07T09:59:00+08:00'},
                           {'valid_until':''}):
                with self.assertRaisesRegex(ValueError,'still bookable'):read({**base,**change})
            with self.assertRaisesRegex(ValueError,'Duplicate'):read(base,{**base,'cny_per_chargeable_kg':50})


if __name__=='__main__':unittest.main()
