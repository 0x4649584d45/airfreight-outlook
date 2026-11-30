import json
from datetime import date
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from forecast import HERE, SERIES, build, assess, case_values, monthidx
from licensed import study, read_inputs


class AmountTests(unittest.TestCase):
    def test_rebuild_and_known_failure(self):
        r=build()
        self.assertEqual(r,json.loads((HERE/"result.json").read_text("utf-8")))
        self.assertEqual([r["point_usd_per_kg"],r["change_usd_per_kg"],r["change_pct"]],[7.36,.21,2.94])
        self.assertEqual(r["historical"]["absolute_error_by_rule"],{"flat":1.19,"half_recent_change":1.38,"full_recent_change":1.57})
        with self.assertRaises(ValueError):
            case_values({"issue":"2026-11-30","available_on":"2026-12-01"})

    def test_same_receipt_scores_different_predictions(self):
        r=build()
        receipt={'id':r['direction_record_id'],'series':SERIES,'period':'2026-12',
                 'actual_usd_per_kg':'7.30','change_pct':'2.098','actual_direction':'up',
                 'call':'up','hit':True,'published':'2027-01-19','source':'https://www.worldacd.com/fixture.pdf',
                 'reference_call':'flat','reference_hit':False}
        future=date(2027,1,20)
        s=assess(r,receipt,future)
        self.assertEqual(s["signed_error"]["half_recent_change"],.06)
        self.assertEqual(s["improvement_over_flat"],.09)
        for patch in ({"actual_usd_per_kg":"9.00"},{"id":"other"},{"series":"PVG"},{"period":"2026-11"}):
            with self.assertRaises(ValueError):
                assess(r,receipt|patch,future)
        with self.assertRaises(ValueError):
            assess(r,receipt,date(2026,11,30))

    def test_rolling_vintage_and_first_print(self):
        i=monthidx("2026-12")
        raw={i:[(date(2027,1,15),D("8")), (date(2027,2,19),D("10"))],
             i-2:[(date(2026,11,20),D("7")), (date(2026,11,30),D("12"))],
             i-3:[(date(2026,10,19),D("6"))]}
        r=study(raw,i,i,date(2027,3,1))
        self.assertEqual(r["rules"]["flat"]["mae"],1)
        self.assertEqual(r["rules"]["half_recent_change"]["mae"],.5)
        self.assertEqual(r["rules"]["prior_year_shift"]["n"],0)
        self.assertEqual(study(raw,i,i,date(2027,1,14))["rows"],[])

    def test_permission_gate_before_read(self):
        with self.assertRaises(ValueError):
            read_inputs(Path("never_opened.csv"),{"series":SERIES,"research_use":False,"reference":"fixture"})
        with TemporaryDirectory() as tmp:
            f=Path(tmp)/"series.csv"
            row=f"{SERIES},2026-10,2026-11-18,7.15,fixture"
            f.write_text("series,period,available_on,value_usd_per_kg,source_reference\n"+row+"\n"+row+"\n",
                         encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"duplicate"):
                read_inputs(f,{"series":SERIES,"research_use":True,"reference":"fixture"})


if __name__=="__main__":
    unittest.main()
