"""Recreate the compact decision input from the RC1 public-data research snapshot."""
import argparse
import calendar
import csv
import hashlib
import json
from datetime import date
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fallback_release(month):
    year, m = map(int, month.split("-"))
    idx = year * 12 + m - 1 + 2
    yr, m0 = divmod(idx, 12)
    return date(yr, m0 + 1, calendar.monthrange(yr, m0 + 1)[1]).isoformat()


def freeze(repo):
    result = repo / "research/results.json"
    cal = repo / "data/trade_calendar.csv"
    data = json.loads(result.read_text("utf-8"))
    with cal.open(encoding="utf-8-sig", newline="") as f:
        calendar_rows = {r["month"]: r for r in csv.DictReader(f)}
    rows = [r for r in data["predictions"] if r["horizon"] == 1]
    selected = data["selected_models"]["1"]
    last = {r["target"]: r for r in rows if r["model"] == "last"}
    def timing(month):
        row = calendar_rows.get(month)
        return ((row["release_date"], "reported_calendar") if row else
                (fallback_release(month), "assumed_two_months_end"))
    records = []
    for r in rows:
        if r["model"] == selected:
            b = last[r["target"]]
            assert all(b[k] == r[k] for k in ("actual", "origin_as_of", "latest_visible_month"))
            basedate, basekind = timing(r["latest_visible_month"])
            actualdate, actualkind = timing(r["target"])
            records.append({"origin_as_of": r["origin_as_of"], "target": r["target"],
                            "base_month": r["latest_visible_month"], "base_release": basedate,
                            "base_release_basis": basekind, "base": b["prediction"],
                            "forecast": r["prediction"], "actual": r["actual"],
                            "actual_release": actualdate, "actual_release_basis": actualkind})
    return {"model": selected, "upstream_sha256": {k: digest(repo/k) for k in
            ("research/results.json","data/trade_calendar.csv")}, "observations": records}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repo", type=Path)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    args.output.write_bytes((json.dumps(freeze(args.repo), indent=2) + "\n").encode("utf-8"))
