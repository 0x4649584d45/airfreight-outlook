"""Numeric outlook for the Hong Kong-to-US monthly yield (standard library)."""
import argparse
import json
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path

HERE = Path(__file__).resolve().parent
SERIES = "WorldACD:Hong-Kong-to-USA:monthly-actual-yield-including-charges:USD/kg"
DIRECTION_ID = "20261123-HKG-US-WACD-M12"


def money(x):
    return D(x).quantize(D(".01"), rounding=ROUND_HALF_UP)


def value(x):
    x = D(str(x))
    if not x.is_finite() or x <= 0:
        raise ValueError("yield must be finite and positive")
    return x


def predict(prior, base):
    prior, base = value(prior), value(base)
    return {k: max(D(".01"), money(base + w * (base-prior))) for k, w in
            (("flat", D(0)), ("half_recent_change", D(".5")), ("full_recent_change", D(1)))}


def monthidx(s):
    d = date.fromisoformat(s + "-01")
    return 12*d.year + d.month-1


def label(i):
    y, m = divmod(i, 12)
    return f"{y:04}-{m+1:02}"


def case_values(c):
    origin = date.fromisoformat(c["issue"])
    if date.fromisoformat(c["available_on"]) >= origin:
        raise ValueError("release must precede origin day")
    base = monthidx(c["baseline_period"])
    if (monthidx(c["previous_period"]), monthidx(c["target_period"]),
        monthidx(origin.strftime("%Y-%m"))) != (base-1, base+2, base+1):
        raise ValueError("incompatible horizon or base")
    return predict(c["previous"], c["baseline"])


def build():
    contract = json.loads((HERE/"contract.json").read_text("utf-8"))
    hist, live = json.loads((HERE/"cited_cases.json").read_text("utf-8"))["cases"]
    if contract["active_rule"] != "half_recent_change" or contract["series"] != SERIES:
        raise ValueError("unknown specification")
    if any(contract[k] != live[k] for k in ("issue", "baseline_period", "target_period")):
        raise ValueError("forecast origin differs from frozen specification")
    rates = case_values(live)
    b = value(live["baseline"])
    h = case_values(hist)
    actual = value(hist["actual"])
    if date.fromisoformat(hist["actual_published"]) <= date.fromisoformat(hist["issue"]):
        raise ValueError("target could not have been prospective")
    active = contract["active_rule"]
    pt = rates[active]
    return {
        "id":"20261130-HKG-US-WACD-M12-AMOUNT","issue":live["issue"],"series":SERIES,
        "direction_record_id":DIRECTION_ID,"target_period":live["target_period"],
        "baseline_period":live["baseline_period"],"baseline_usd_per_kg":float(b),
        "prior_period":live["previous_period"],"prior_usd_per_kg":float(live["previous"]),
        "point_usd_per_kg":float(pt),"change_usd_per_kg":float(pt-b),
        "change_pct":float(money((pt/b-1)*100)), "unit":"USD/chargeable kg; actual yield including charges",
        "method":"最近一个月绝对变动向目标期延伸一半，仅加一次；0.5 是预先指定的研究假设，尚未用该航线样本验证。",
        "benchmark_usd_per_kg":float(rates["flat"]), "rules_usd_per_kg":{k:float(v) for k,v in rates.items()},
        "historical":{"n":1,"origin":hist["issue"],"target":hist["target_period"],"actual":float(actual),
            "point_usd_per_kg":float(h[active]),"mae_usd_per_kg":float(abs(h[active]-actual)),
            "benchmark_mae_usd_per_kg":float(abs(h["flat"]-actual)),
            "absolute_error_by_rule":{k:float(abs(v-actual)) for k,v in h.items()},
            "note":"已知结果后选取的一个反转月，用于说明预测能错多远；它不能估计典型误差。"},
        "interval":None,"interval_note":"缺乏可依法滚动评估的连续同航线历史；尚无经覆盖率检验的预测区间。",
        "earliest_resolution":"2027-01-01","actual":None,
        "resolution_rule":"使用首次核实的 WorldACD 12 月月报 Hong Kong to USA 当月含费收益；冻结三种点估计按美分计算绝对误差，带符号误差=预测−实际。",
        "source_urls":[live["source"],hist["source"],hist["actual_source"]]
    }


def assess(result, receipt, today):
    import sys
    if str(HERE.parent) not in sys.path:
        sys.path.insert(0, str(HERE.parent))
    from outlook.score import score
    call = json.loads((HERE.parent/"outlook/2026-11-23-hkg.json").read_text("utf-8"))
    if not (receipt.get("id") == result["direction_record_id"] == call["id"] and
            receipt.get("series") == result["series"] == call["series"] and
            receipt.get("period") == result["target_period"] == call["target_period"] and
            call["baseline_period"] == result["baseline_period"] and
            value(call["baseline_usd_per_kg"]) == value(result["baseline_usd_per_kg"])):
        raise ValueError("different lane, period or baseline")
    if date.fromisoformat(receipt["published"]) < date.fromisoformat(result["earliest_resolution"]):
        raise ValueError("actual predates end of target month")
    verified = score(call, receipt["series"], receipt["period"], receipt["actual_usd_per_kg"],
                     receipt["published"], receipt["source"], today)
    if any(receipt.get(k) != v for k,v in verified.items()):
        raise ValueError("inconsistent original receipt")
    actual = value(receipt["actual_usd_per_kg"])
    if actual != money(actual):
        raise ValueError("expected a published yield to the nearest cent")
    rates = {k:value(v) for k,v in result["rules_usd_per_kg"].items()}
    errors = {k:v-actual for k,v in rates.items()}
    return {"id":result["id"],"actual_usd_per_kg":float(actual),"published":receipt["published"],
            "source":receipt["source"],"signed_error":{k:float(v) for k,v in errors.items()},
            "absolute_error":{k:float(abs(v)) for k,v in errors.items()},
            "improvement_over_flat":float(abs(errors["flat"])-abs(errors["half_recent_change"]))}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group()
    g.add_argument("--output", type=Path, help="write reconstructed forecast JSON; defaults to stdout")
    g.add_argument("--score", type=Path, help="score frozen numeric outlook from a reviewed WorldACD receipt")
    args=p.parse_args()
    if args.score:
        forecast=json.loads((HERE/"result.json").read_text("utf-8"))
        receipt=json.loads(args.score.read_text("utf-8-sig"))
        outcome=assess(forecast, receipt, datetime.now(timezone(timedelta(hours=8))).date())
    else:
        outcome=build()
    report=json.dumps(outcome,ensure_ascii=False,indent=2,allow_nan=False)+"\n"
    if args.output:
        args.output.write_bytes(report.encode("utf-8"))
    else:
        print(report)


if __name__ == "__main__":
    main()
