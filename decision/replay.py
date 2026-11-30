"""Offline paired decision replay on the H1 customs-cost proxy; standard library only."""
import argparse
import calendar
import hashlib
import json
import math
from datetime import date
from pathlib import Path
from statistics import fmean

ROOT = Path(__file__).resolve().parent
FROZEN_SHA256 = "1d6889f83b0227c815d9254eb5eaa4027209a12eb7355b95c1e2eb4162f5f161"
NAMES = {"spot": "临近出运采购", "fixed": "固定保障 50%", "signal": "按信号保障 25% 或 75%"}


def month_number(month):
    iso = date.fromisoformat(month+"-01")
    return iso.year * 12 + iso.month - 1


def validate(rows):
    if len(rows) != 24 or rows[0]["target"] != "2023-03" or rows[-1]["target"] != "2025-02":
        raise ValueError("Expected the original 24-month common evaluation window")
    prev = None
    for r in rows:
        t = month_number(r["target"])
        issued = date.fromisoformat(r["origin_as_of"])
        if (prev is not None and t != prev + 1) or month_number(r["origin_as_of"][:7]) + 1 != t:
            raise ValueError("Expected contiguous next-calendar-month decisions")
        if (issued.day != calendar.monthrange(issued.year, issued.month)[1] or
                month_number(r["base_month"]) >= t or
                not date.fromisoformat(r["base_release"]) <= issued < date.fromisoformat(r["actual_release"])):
            raise ValueError("Decision information crosses the availability boundary")
        if any(not math.isfinite(r[k]) or r[k] <= 0 for k in ("forecast","base","actual")):
            raise ValueError("Expected finite positive cost/forecast inputs")
        prev = t


def lock_plan(base, forecast, premium_pct):
    # Deliberately has no realized-price or realized-demand argument.
    quote = base * (1 + premium_pct/100)
    return quote, {"spot": 0.0, "fixed": 0.5, "signal": 0.75 if forecast > quote else 0.25}


def unit_cost(share, quote, spot, realized, planned=1):
    reserved = planned * share
    return (reserved * quote + max(0, realized - reserved) * spot) / realized


def score_strategy(name, costs, shares, rows):
    k = math.ceil(.10 * len(costs))
    top = sorted(range(len(costs)), key=lambda i: -costs[i])[:k]
    return dict(id=name, name=NAMES[name], mean_cost=fmean(costs),
                tail_cost=fmean(costs[i] for i in top), tail_n=k,
                mean_lock_share=fmean(shares), worst_month=rows[top[0]]["target"],
                tail_months=[rows[i]["target"] for i in top])


def evaluate(rows, scenario_id, realized, premium_pct=3):
    names = {"committed": ("承诺货量全数兑现", "每月计划与实际均为 1 毛重公斤。"),
             "uncertain": ("增量货源仅兑现六成", "各策略均按 1 公斤计划，最终只有 0.60 公斤，已购未用舱位照付且无转售。")}
    months = []
    for row in rows:
        quote, shares = lock_plan(row["base"], row["forecast"], premium_pct)
        costs = {name: unit_cost(share, quote, row["actual"], realized) for name, share in shares.items()}
        months.append({**row, "lock_quote": quote, "signal_share": shares["signal"], "costs": costs})
    strat = {s:score_strategy(s, [r["costs"][s] for r in months],
                             [r["signal_share"] if s == "signal" else (.50 if s == "fixed" else 0.0)
                              for r in months], months) for s in NAMES}
    gain = {}
    for cmp in ("fixed", "spot"):
        for metric in ("mean","tail"):
            gain["vs_"+cmp+"_"+metric] = strat[cmp][metric+"_cost"]-strat["signal"][metric+"_cost"]
        gain["fee_ceiling_vs_"+cmp] = max(0, gain["vs_"+cmp+"_mean"])
    gain["fee_ceiling_vs_best_simple"] = min(gain["fee_ceiling_vs_spot"],gain["fee_ceiling_vs_fixed"])
    # Converts the mean/tail tradeoff into a decision; the fee is a uniform cost per shipped kg.
    risk_rows = []
    for weight in (0,.5,1):
        score = {k:(1-weight)*s["mean_cost"] + weight*s["tail_cost"] for k,s in strat.items()}
        gain_vs_best = min(score["spot"],score["fixed"]) - score["signal"]
        risk_rows.append({"tail_weight":weight,"best_strategy":min(score,key=score.get),
                          "gain_vs_best_simple":gain_vs_best,"fee_ceiling":max(0,gain_vs_best)})
    same_share = strat["signal"]["mean_lock_share"]
    same_cost = fmean(unit_cost(same_share,r["lock_quote"],r["actual"],realized) for r in months)
    return dict(id=scenario_id, name=names[scenario_id][0], description=names[scenario_id][1],
                planned_kg=1,realized_kg=realized,premium_pct=premium_pct,strategies=list(strat.values()),
                value=gain,risk_preferences=risk_rows,matched_share_diagnostic={
                    "constant_share":same_share,"mean_cost":same_cost,
                    "mean_advantage_over_constant":same_cost-strat["signal"]["mean_cost"]},months=months)


def generate():
    data = (ROOT/"inputs.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != FROZEN_SHA256:
        raise ValueError("Frozen input checksum mismatch")
    source = json.loads(data)
    rows = source["observations"]
    validate(rows)
    scenarios = [evaluate(rows,n,q) for n,q in (("committed",1),("uncertain",.6))]
    sensitivity=[]
    for name, q in (("committed",1),("uncertain",.6)):
        for prem in (0,3,6):
            r = evaluate(rows,name,q,prem)
            sensitivity.append(dict(id=name,premium_pct=prem,value=r["value"]))
    return {"version":"decision-replay-v1","unit":"USD/gross-kg","cost_denominator":"actually shipped gross kg",
            "scope":"中国原产货物空运入美海关运保杂费代理；每月历史经验情景，非航线买价或获利记录。",
            "period":{"start":rows[0]["target"],"end":rows[-1]["target"],"n":len(rows)},
            "signal":{"model":source["model"],"horizon":"next calendar month",
                      "price_type":"customs charges per gross kilogram","premium_pct":3,
                      "inputs_sha256":FROZEN_SHA256},
            "scenarios":scenarios,"premium_sensitivity":sensitivity}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, default=ROOT/"result.json")
    args = p.parse_args()
    args.output.write_bytes((json.dumps(generate(), ensure_ascii=False, indent=2, allow_nan=False)+"\n").encode("utf-8"))
