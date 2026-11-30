"""Pair a changing cargo basket with a fixed basket estimated before evaluation."""
import csv
from pathlib import Path
import numpy as np
from research.run import idx, number


def monthly_signals(path):
    if not path.is_file(): return {}
    panel={}
    with path.open(encoding="utf-8-sig",newline="") as f:
        for row in csv.DictReader(f):
            t,k=idx(row["month"]),row["hs2"]
            group=panel.setdefault(t,{})
            if k in group: raise ValueError(f"duplicate HS2 month/cell {(t,k)}")
            w,c=number(row["air_weight_kg"]),number(row["air_charges_usd"])
            if w and w>0 and c is not None and c>=0: group[k]=(w,c)
    result={}
    for t,obs in panel.items():
        if not obs: continue
        total=sum(w for w,c in obs.values())
        shares={k:w/total for k,(w,c) in obs.items()}
        unit={k:c/w for k,(w,c) in obs.items()}
        avg=sum(shares[k]*unit[k] for k in obs)
        # Reference weights are determined using only months before this observation.
        ref={}
        for lag in range(1,13):
            for k,(w,_) in panel.get(t-lag,{}).items():
                if k in obs: ref[k]=ref.get(k,0.)+w
        fixed=sum(w*unit[k] for k,w in ref.items())/sum(ref.values()) if ref else np.nan
        result[t]=[sum(v*v for v in shares.values()),max(shares.values()),
                   sum(shares.get(k,0) for k in ("84","85")),sum(shares.get(k,0) for k in ("61","62")),
                   sum(shares[k]*(unit[k]-avg)**2 for k in obs)**.5,avg-fixed]
    return result


def study(path: Path, holdout_start: str, end: str):
    if not path.is_file():
        return {"status":"unavailable","reason":"缺少已核验的月度 HS2 分品类航空费用和重量。"}
    panel={}
    with path.open(encoding="utf-8-sig",newline="") as f:
        for row in csv.DictReader(f):
            key=(idx(row["month"]),row["hs2"])
            if key in panel:
                raise ValueError(f"duplicate HS2 month/cell {key}")
            w=number(row["air_weight_kg"]); c=number(row["air_charges_usd"])
            if w and w>0 and c is not None and c>=0:
                panel[key]=(w,c)
    start=idx(holdout_start); stop=idx(end)
    if not panel: return {"status":"unavailable","reason":"无可用 HS2 明细。"}
    codes={k for _,k in panel}
    # Base period ends before selection freeze (4 months pre-holdout) and release lag (2).
    base=list(range(start-17,start-5))
    basket={k:sum(panel[t,k][0] for t in base) for k in codes if all((t,k) in panel for t in base)}
    if not basket: return {"status":"insufficient","reason":"固定基期缺少连续 12 月的可比品类。"}
    # Fix the basket without looking at any holdout months. Exclude tiny categories
    # which would otherwise prevent a monthly comparison whenever their weight is zero.
    all_base_weight=sum(w for (t,_),(w,_) in panel.items() if t in base)
    eligible=basket
    basket={}; total=0
    for k,w in sorted(eligible.items(),key=lambda item:(-item[1],item[0])):
        basket[k]=w; total+=w
        if total>=.95*all_base_weight: break
    shares={k:w/total for k,w in basket.items()}
    rows=[]
    for t in range(start,stop+1):
        obs={k:panel[t,k] for k in codes if (t,k) in panel}
        if not obs or any(k not in obs for k in basket):
            continue
        w=sum(v[0] for v in obs.values()); actual=sum(v[1] for v in obs.values())/w
        fixed=sum(shares[k]*obs[k][1]/obs[k][0] for k in basket)
        # Matched basket actual isolates mix effects from categories absent in base.
        matched=sum(obs[k][1] for k in basket)/sum(obs[k][0] for k in basket)
        from research.run import label
        rows.append({"month":label(t),"actual":actual,"matched":matched,"fixed":fixed,
                     "mix_gap_usd_kg":matched-fixed,"weight_coverage":sum(obs[k][0] for k in basket)/w})
    return {"status":"computed" if rows else "insufficient","n_months":len(rows),"n_categories":len(basket),
            "base_weight_coverage":total/all_base_weight,"base_weights":shares,"rows":rows,
            "mean_abs_mix_gap":float(np.mean([abs(r["mix_gap_usd_kg"]) for r in rows])) if rows else None}
