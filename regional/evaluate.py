"""Same-vintage, two-observation-month numerical magnitude audit (standard library)."""
import csv
import json
import statistics
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
RULES = {"last": 0, "half": .5, "full": 1}


def shift(month, steps):
    y, m = map(int, month.split("-"))
    y, m = divmod(y * 12 + m - 1 + steps, 12)
    return f"{y:04d}-{m + 1:02d}"


def simulate(rows, target):
    base = shift(target, -2)
    end = date.fromisoformat(target + "-01") - timedelta(days=1)
    if base not in rows:
        return None, "基月无首次发布档案"
    issue = rows[base]
    if date.fromisoformat(issue["date_published"]) > end:
        return None, "基月迟于决策日发布"
    if not issue["prior_month_same_vintage"]:
        return None, "基月发布表缺前一月"
    b, a = float(issue["initial"]), float(issue["prior_month_same_vintage"])
    return {"target": target, "decision_cutoff": end.isoformat(), "base_month": base,
            "source_published": issue["date_published"], "base": b, "prior": a,
            "predictions": {k: round(b + w * (b-a), 6) for k, w in RULES.items()}}, None


def build(rows):
    samples, gaps = [], []
    for offset in range(25):
        t = shift("2024-10", offset)
        prediction, reason = simulate(rows, t)
        if t not in rows:
            reason = "目标月无已核实首次发布值"
        if reason:
            gaps.append({"target": t, "reason": reason})
            continue
        actual = float(rows[t]["initial"])
        assert rows[t]["date_published"] > prediction["decision_cutoff"]
        samples.append({**prediction, "actual": actual, "actual_date": rows[t]["date_published"]})
    summaries = {}
    for k in RULES:
        errors = [x["predictions"][k] - x["actual"] for x in samples]
        summaries[k] = {
            "mae_index_points": round(statistics.mean(abs(e) for e in errors), 4),
            "magnitude_mae_pp": round(statistics.mean(abs(e) * 100 / x["base"] for e, x in zip(errors, samples)), 4),
            "mean_signed_error_points": round(statistics.mean(errors), 4),
        }
    return {"scope":"BLS Asia inbound air freight index; 2000=100", "n": len(samples),
            "metrics": summaries, "gaps": gaps, "months": samples,
            "next_region_example": simulate(rows, "2026-12")[0]}


def read():
    with (HERE/"bls_table10.csv").open(encoding="utf-8-sig", newline="") as f:
        records = list(csv.DictReader(f))
    rows = {r["month"]: r for r in records}
    assert len(rows) == len(records)
    return rows


if __name__ == "__main__":
    result = build(read())
    (HERE/"result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
    print(result["n"], result["metrics"])
