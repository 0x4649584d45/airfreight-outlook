import csv
import json
import math
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import server
from route_search.shanghai_experiment import weekly as w


class LockRegisterTests(unittest.TestCase):
    def test_freeze_is_visible_only_for_precise_decision_and_registered_series(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp); table=folder/"prices.csv"; shelf=folder/"registered";shelf.mkdir()
            fields=(w.BASE/"prices.csv").read_text(encoding="utf-8-sig").splitlines()[0].split(",")
            first=date(2024,1,1); d=first+90*w.W
            with table.open("w",newline="",encoding="utf-8") as f:
                out=csv.DictWriter(f,fieldnames=fields);out.writeheader()
                for i in range(90):
                    week=first+i*w.W
                    out.writerow(dict(series_id="isolated-test",spec_id=w.SPEC,buyer_role="freight_forwarder",
                        departure_week=str(week),available_at=w.cut(week+w.W).isoformat(),price_type=w.TYPES[0],
                        cny_per_chargeable_kg=round(40+math.sin(i*0.2),2),source_url="https://example.org/qa",
                        evidence_sha256="a"*64,rights_ref="synthetic fixture"))
            qs,series=w.load_quotes(table)
            exp=w.Experiment(qs,series,{k:{} for k in w.FACTORS},{})
            at=w.cut(d)+timedelta(minutes=15)
            self.assertEqual(server.lock_card_records(folder,at),{})
            record=w.freeze(exp,d,at);file=shelf/("forecast-"+d.strftime("%Y%m%d")+".json")
            def put(obj):
                file.write_text(json.dumps(obj),encoding="utf-8")
            put(record)
            card=server.lock_card_records(folder,at)[str(d)]
            self.assertEqual(card["series"],series[0]);self.assertEqual(card["start"],str(d+2*w.W))
            self.assertEqual(card["point"],record["predictions"][record["selected"]])
            self.assertEqual(card["last_mae"],record["historical_comparison"]["last_mae"])
            self.assertEqual(server.lock_card_records(folder,at-timedelta(seconds=1)),{})
            for change in (dict(target_start=str(d+w.W)),dict(series_id="another series"),
                           dict(protocol="other"),dict(spec_id="500 kg real weight"),dict(status="ready"),
                           dict(change_pct=999),dict(registered_at=w.cut(d+w.W).isoformat())):
                put(record|change);self.assertEqual(server.lock_card_records(folder,at),{})


if __name__ == "__main__": unittest.main()
