"""Offline layout/rollback checks for the official ZIP adapter; fixtures are test-only."""
import csv
import tempfile
import unittest
import zipfile
from pathlib import Path
if __package__:
    from .refresh_census import parse, refresh
else:
    from refresh_census import parse, refresh


def make_test_archive(path, wrong_control=False):
    def record(width, fields):
        r=bytearray(b" "*width)
        for start,end,value in fields:
            buf=str(value).zfill(end-start+1).encode("ascii")
            assert len(buf)==end-start+1
            r[start-1:end]=buf
        return bytes(r)+b"\r\n"
    c=record(580,[(1,4,5700),(35,40,202402),(191,205,101),(206,220,402 if wrong_control else 401)])
    d=b"".join(record(688,[(1,10,hs),(11,14,cty),(23,28,202402),(239,253,w),(254,268,cost)])
               for hs,cty,w,cost in [(101210010,5700,80,160),(8501100010,5700,21,241),(8501100010,5820,90,300)])
    with zipfile.ZipFile(path,"w",compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("imp_cty.txt",c);z.writestr("IMP_DETL.TXT",d)


class TestAdapter(unittest.TestCase):
    def test_origin_month_chapter_and_independent_control(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"IMDB2402.ZIP";make_test_archive(path)
            groups,total,n=parse(path,"2024-02")
            self.assertEqual((dict(groups),total,n),({"01":[160,80],"85":[241,21]},(401,101),2))
            with self.assertRaisesRegex(ValueError,"reference month"): parse(path,"2024-01")
            make_test_archive(path,wrong_control=True)
            with self.assertRaisesRegex(ValueError,"independent"): parse(path,"2024-02")

    def test_failed_batch_leaves_source_and_candidate_untouched(self):
        with tempfile.TemporaryDirectory() as td:
            base=Path(td);out=base/"candidate";zipdir=base/"input";zipdir.mkdir()
            market=base/"market.csv"
            market.write_text("month,cost_usd_kg,air_charges_usd,air_weight_kg\n2024-01,4,4,1\n",encoding="ascii")
            (base/"hs2.csv").write_text("month,hs2,air_charges_usd,air_weight_kg\n2024-01,01,4,1\n",encoding="ascii")
            before=market.read_bytes();make_test_archive(zipdir/"IMDB2402.ZIP")
            with self.assertRaises(FileNotFoundError): refresh("2024-02","2024-03",zipdir,base,out)
            self.assertEqual(before,market.read_bytes());self.assertFalse(out.exists())
            refresh("2024-02","2024-02",zipdir,base,out)
            with (out/"market.csv").open() as handle: final=list(csv.DictReader(handle))
            self.assertEqual([r["month"] for r in final],["2024-01","2024-02"])
            self.assertEqual(final[-1]["air_charges_usd"],"401")

if __name__=="__main__": unittest.main()
