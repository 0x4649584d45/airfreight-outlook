"""Audit stored market, HS chapter totals and download receipts, independent of pandas."""
import argparse, collections, csv, decimal, hashlib, json, re
from pathlib import Path
if __package__:
    from .refresh_census import periods
else:
    from refresh_census import periods

def audit(folder):
    def rows(filename):
        with (folder/filename).open(encoding="utf-8-sig",newline="") as f: return list(csv.DictReader(f))
    market=rows("market.csv"); detail=rows("hs2.csv")
    months=[r["month"] for r in market]
    if not months or months!=list(periods(months[0],months[-1])): raise ValueError("gap/duplicate/order error")
    detail_totals=collections.defaultdict(lambda:[0,0]); seen=set()
    for r in detail:
        p,hs=r["month"],r["hs2"]
        if not re.fullmatch("[0-9]{2}",hs) or not 1<=int(hs)<=99 or (p,hs) in seen:
            raise ValueError(f"invalid or duplicate {p}/{hs}")
        seen.add((p,hs)); detail_totals[p][0]+=int(r["air_charges_usd"]);detail_totals[p][1]+=int(r["air_weight_kg"])
    receipts={}
    for name in ("schott_manifest.csv","census_manifest.csv"):
        if (folder/name).exists():
            local_months=set()
            for r in rows(name):
                if r["month"] in local_months: raise ValueError(f"duplicate receipt in {name}: {r['month']}")
                local_months.add(r["month"])
                if not re.fullmatch("[0-9a-f]{64}",r["sha256"]) or int(r["archive_bytes"])<=0 or int(r["china_detail_records"])<=0:
                    raise ValueError(f"invalid receipt for {r['month']}")
                receipts[r["month"]]=r
    if set(months)!=set(receipts) or set(months)!=set(detail_totals): raise ValueError("inconsistent month coverage")
    for r in market:
        p=r["month"]; c,w=int(r["air_charges_usd"]),int(r["air_weight_kg"])
        if [c,w]!=detail_totals[p] or c<=0 or w<=0: raise ValueError(f"month {p}: totals mismatch")
        if abs(decimal.Decimal(c)/w-decimal.Decimal(r["cost_usd_kg"]))>decimal.Decimal("0.000000000051"):
            raise ValueError(f"month {p}: imprecise ratio")
    return {"start":months[0],"end":months[-1],"months":len(months),"hs2_month_rows":len(detail),
            "unique_chapters":len({k[1] for k in seen}),"source_detail_records":sum(int(r["china_detail_records"]) for r in receipts.values()),
            "active_source_bytes":sum(int(r["archive_bytes"]) for r in receipts.values()),
            "largest_source_file_bytes":max(int(r["archive_bytes"]) for r in receipts.values()),
            "market_sha256":hashlib.sha256((folder/"market.csv").read_bytes()).hexdigest(),
            "hs2_sha256":hashlib.sha256((folder/"hs2.csv").read_bytes()).hexdigest(),
            "source_manifest_sha256":{n:hashlib.sha256((folder/n).read_bytes()).hexdigest()
                for n in ("schott_manifest.csv","census_manifest.csv") if (folder/n).exists()}}

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--folder",type=Path,default=Path(__file__).resolve().parents[1]/"data")
    args=ap.parse_args();print(json.dumps(audit(args.folder),indent=2))
