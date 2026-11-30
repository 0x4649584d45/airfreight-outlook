"""Local replay of fixed numeric rules on timestamped, permitted HKG-US yields."""
import argparse
import calendar
import csv
from datetime import date
from decimal import Decimal as D
import json
from pathlib import Path
from forecast import SERIES, label, monthidx, money, predict, value


def read_inputs(path, grant):
    if grant.get("series") != SERIES or grant.get("research_use") is not True or not grant.get("reference", "").strip():
        raise ValueError("an exact-series research-use grant and its reference are required")
    out, keys = {}, set()
    with path.open(encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f):
            i = monthidx(r["period"])
            pub = date.fromisoformat(r["available_on"])
            if (r["series"] != SERIES or not r["source_reference"].strip()
                    or monthidx(pub.strftime("%Y-%m")) <= i):
                raise ValueError("scope, source or availability is inconsistent")
            if (i,pub) in keys:
                raise ValueError("duplicate/ambiguous same-day vintage")
            keys.add((i,pub))
            out.setdefault(i,[]).append((pub,value(r["value_usd_per_kg"])))
    return {i:sorted(v) for i,v in out.items()}


def asof(data, i, origin):
    vs=[v for day,v in data.get(i,()) if day < origin]
    return vs[-1] if vs else None


def end_of_month(i):
    first=date.fromisoformat(label(i)+"-01")
    return first.replace(day=calendar.monthrange(first.year,first.month)[1])


def study(data, start, end, known_on):
    if start > end:
        raise ValueError("start must precede end")
    rules=("flat","half_recent_change","full_recent_change","prior_year_shift")
    rows=[]
    for target in range(start,end+1):
        base, origin = target-2, end_of_month(target-1)
        if origin > known_on:
            continue
        a=data.get(target)
        b, prior=asof(data,base,origin),asof(data,base-1,origin)
        if not a or a[0][0] > known_on or b is None or prior is None:
            continue
        preds=predict(prior,b)
        old_b,old_t=asof(data,base-12,origin),asof(data,target-12,origin)
        if old_b is not None and old_t is not None:
            preds["prior_year_shift"]=max(D(".01"), money(b+old_t-old_b))
        actual=a[0][1]
        rows.append(dict(period=label(target),origin=str(origin),base=float(b),actual=float(actual),
                         actual_published=a[0][0].isoformat(), errors={k:float(v-actual) for k,v in preds.items()}))
    def metrics(key):
        common=[r for r in rows if key in r["errors"]]
        if not common:return {"n":0}
        n=len(common)
        return dict(n=n,mae=sum(abs(r["errors"][key]) for r in common)/n,
                    bias=sum(r["errors"][key] for r in common)/n,
                    rmse=(sum(r["errors"][key]**2 for r in common)/n)**.5,
                    mean_abs_change_error_pp=sum(abs(r["errors"][key])*100/r["base"] for r in common)/n,
                    same_months_flat_mae=sum(abs(r["errors"]["flat"]) for r in common)/n)
    return dict(series=SERIES,as_of=known_on.isoformat(),planned_targets=end-start+1,
                rules={k:metrics(k) for k in rules}, rows=rows)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data",required=True,type=Path)
    p.add_argument("--grant",required=True,type=Path)
    p.add_argument("--start",required=True,help="first target YYYY-MM")
    p.add_argument("--end",required=True,help="last target YYYY-MM")
    p.add_argument("--as-of",required=True,type=date.fromisoformat)
    args=p.parse_args()
    print(json.dumps(study(read_inputs(args.data,json.loads(args.grant.read_text("utf-8-sig"))),
                           monthidx(args.start),monthidx(args.end),args.as_of),
                     indent=2,ensure_ascii=False,allow_nan=False))
