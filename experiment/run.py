"""Stdlib-only, frozen-input, next-calendar-month directional experiment."""
import argparse
import calendar
import csv
import datetime as dt
import hashlib
import json
import math
import statistics
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CLASSES = ("down", "flat", "up")
MODELS = ("seasonal_median", "causal_majority", "flat", "momentum")


def idx(month):
    year, month = map(int, month[:7].split("-"))
    return year * 12 + month - 1


def label(i):
    year, month = divmod(i, 12)
    return f"{year:04d}-{month + 1:02d}"


def day10(i):
    return dt.date.fromisoformat(label(i) + "-10")


def month_end(i):
    year, month = divmod(i, 12)
    return dt.date(year, month + 1, calendar.monthrange(year, month + 1)[1])


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def load(inputs=ROOT / "inputs"):
    provenance = inputs / "PROVENANCE.json"
    if provenance.exists():
        for name, expected in json.loads(provenance.read_text(encoding="utf-8"))["sha256"].items():
            actual = hashlib.sha256((inputs / name).read_bytes()).hexdigest()
            if actual != expected:
                raise ValueError(f"Frozen input checksum mismatch: {name}. Review and version changed data explicitly.")
    series = {}
    mirror = "https://api.db.nomics.world/v22/series/BLS/ei/EIUIC1312?observations=1"
    for row in read_csv(inputs / "external.csv"):
        if row["asia_inbound_index"]:
            i = idx(row["month"])
            series[i] = dict(value=float(row["asia_inbound_index"]),
                             release=month_end(i + 2), source=mirror,
                             vintage="revised_mirror", availability="assumed_conservative")
    for filename in ("verified_early_releases.csv", "bls_releases.csv"):
        for row in read_csv(inputs / filename):
            series[idx(row["month"])] = dict(value=float(row["asia_inbound_index"]),
                release=dt.date.fromisoformat(row["release_date"]), source=row["source"],
                vintage="archived_release_reading", availability="verified_release")
    series[idx("2025-12")]["vintage"] = "prior_month_archived_revision"
    # An official missing month remains absent rather than receiving a filled value.
    return series


def direction(percent):
    return "down" if percent < -2 else "up" if percent > 2 else "flat"


def visible(series, as_of):
    return {i: row for i, row in series.items() if row["release"] < as_of}


def change(target, base):
    return (target / base - 1) * 100


def historic_returns(series, as_of, target, gap, seasonal=False):
    known = visible(series, as_of)
    return [change(known[t]["value"], known[t - gap]["value"])
            for t in sorted(known) if target - 120 <= t < target and t - gap in known
            and (not seasonal or t % 12 == target % 12)]


def forecast(series, as_of):
    known = visible(series, as_of)
    if len(known) < 36:
        return None
    base_month = max(known)
    target = idx(as_of.isoformat()) + 1
    gap = target - base_month
    all_returns = historic_returns(series, as_of, target, gap)
    counts = Counter(direction(value) for value in all_returns)
    # Declared class tie order: flat, up, down.
    majority = max(("flat", "up", "down"), key=lambda name: counts[name])
    majority_point = statistics.median([v for v in all_returns if direction(v) == majority]) if counts else 0.0
    seasonal = historic_returns(series, as_of, target, gap, seasonal=True)
    seasonal_point = statistics.median(seasonal) if len(seasonal) >= 5 else majority_point
    base = known[base_month]["value"]
    momentum = ((base / known[base_month - 3]["value"]) ** (gap / 3) - 1) * 100 if base_month - 3 in known else 0.0
    points = dict(seasonal_median=seasonal_point, causal_majority=majority_point,
                  flat=0.0, momentum=momentum)
    return dict(issue_date=as_of.isoformat(), target_month=label(target),
                base_month=label(base_month), base_index=base,
                base_release_date=known[base_month]["release"].isoformat(),
                base_source=known[base_month]["source"], base_vintage=known[base_month]["vintage"],
                base_availability=known[base_month]["availability"], calendar_gap=gap,
                training_return_n=len(all_returns), seasonal_return_n=len(seasonal),
                forecasts={model: dict(change_pct=round(p, 8), direction=direction(p),
                    index=round(base * (1 + p / 100), 8)) for model, p in points.items()})


def replay(series, end):
    result = []
    for origin in range(min(series) + 38, idx(end.isoformat()) + 1):
        row = forecast(series, day10(origin))
        if row is None:
            continue
        t = idx(row["target_month"])
        if t in series:
            actual = series[t]
            delta = change(actual["value"], row["base_index"])
            row.update(actual_index=actual["value"], actual_change_pct=round(delta, 8),
                       actual_direction=direction(delta), actual_release_date=actual["release"].isoformat(),
                       actual_source=actual["source"], actual_vintage=actual["vintage"])
        result.append(row)
    return result


def matured(row, cutoff):
    return "actual_release_date" in row and row["actual_release_date"] < cutoff.isoformat()


def wilson(hits, n):
    if not n:
        return None
    z = 1.959963984540054
    p, den = hits / n, 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(mid - half, 6), round(mid + half, 6)]


def score(rows, model):
    confusion = {actual: {predicted: 0 for predicted in CLASSES} for actual in CLASSES}
    for row in rows:
        confusion[row["actual_direction"]][row["forecasts"][model]["direction"]] += 1
    n = len(rows)
    hits = sum(confusion[name][name] for name in CLASSES)
    support = {name: sum(confusion[name].values()) for name in CLASSES}
    recall = {name: confusion[name][name] / support[name] if support[name] else None for name in CLASSES}
    return dict(n=n, correct=hits, accuracy=round(hits / n, 6) if n else None,
                accuracy_wilson_95=wilson(hits, n), actual_class_counts=support,
                predicted_class_counts=dict(Counter(row["forecasts"][model]["direction"] for row in rows)),
                recall=recall, balanced_accuracy=statistics.mean(v for v in recall.values() if v is not None) if n else None,
                confusion_rows_actual_columns_predicted=confusion)


def quantile(values, p):
    values = sorted(values)
    position = (len(values) - 1) * p
    low = int(position)
    high = math.ceil(position)
    return values[low] + (values[high] - values[low]) * (position - low)


def interval(row, history, model):
    cutoff = dt.date.fromisoformat(row["issue_date"])
    past = [old for old in history if old["target_month"] < row["target_month"] and matured(old, cutoff)][-120:]
    residuals = [old["actual_change_pct"] - old["forecasts"][model]["change_pct"] for old in past]
    if len(residuals) < 24:
        return dict(n=len(residuals), change_pct_80=None, index_80=None)
    point = row["forecasts"][model]["change_pct"]
    lo, hi = (point + quantile(residuals, p) for p in (0.1, 0.9))
    return dict(n=len(residuals), change_pct_80=[round(lo, 6), round(hi, 6)],
                index_80=[round(row["base_index"] * (1 + x / 100), 6) for x in (lo, hi)])


def paired_test(rows, chosen, comparator):
    wins = losses = ties = 0
    for row in rows:
        a = row["forecasts"][chosen]["direction"] == row["actual_direction"]
        b = row["forecasts"][comparator]["direction"] == row["actual_direction"]
        wins += a and not b
        losses += b and not a
        ties += a == b
    discordant = wins + losses
    p = min(1.0, 2 * sum(math.comb(discordant, k) for k in range(min(wins, losses) + 1)) / 2 ** discordant) if discordant else 1.0
    return dict(wins=wins, losses=losses, ties=ties, exact_two_sided_sign_p=round(p, 6))


def experiment(series, contract):
    as_of = dt.date.fromisoformat(contract["latest_as_of"])
    history = replay(series, as_of)
    selection_cutoff = dt.date.fromisoformat(contract["selection_cutoff"])
    selection = [r for r in history if contract["selection_target_start"] <= r["target_month"] <= contract["selection_target_end"] and matured(r, selection_cutoff)]
    selection_scores = {model: score(selection, model) for model in MODELS}
    chosen = max(contract["candidate_order_for_accuracy_ties"], key=lambda model: selection_scores[model]["accuracy"])
    test = [r for r in history if contract["test_target_start"] <= r["target_month"] <= contract["test_target_end"] and matured(r, as_of)]
    missing = [label(t) for t in range(idx(contract["test_target_start"]), idx(contract["test_target_end"]) + 1) if not any(r["target_month"] == label(t) for r in test)]
    for row in test:
        row["selected_model_interval"] = interval(row, history, chosen)
    scored_intervals = [r for r in test if r["selected_model_interval"]["change_pct_80"] is not None]
    covered = sum(r["selected_model_interval"]["change_pct_80"][0] <= r["actual_change_pct"] <= r["selected_model_interval"]["change_pct_80"][1] for r in scored_intervals)
    latest = forecast(series, as_of)
    latest["selected_model"] = chosen
    latest["call"] = latest["forecasts"][chosen]
    latest["uncertainty"] = interval(latest, history, chosen)
    latest["confidence"] = "low: small retrospective test, regional proxy, historical release assumptions and unreconstructed revisions"
    latest["business_use"] = "Scenario planning for capacity and procurement; update with current lane quotes, not a China-US quote or a budget price."
    files = [ROOT / "CONTRACT.json", *sorted((ROOT / "inputs").glob("*"))]
    return dict(protocol=contract, input_sha256={str(p.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest() for p in files if p.is_file()},
                selected_model=chosen, selection_scores=selection_scores,
                test=dict(planned_n=24, actual_n=len(test), missing_target_months=missing,
                    scores={model: score(test, model) for model in MODELS},
                    sensitivity_excluding_december_2025={model: score([r for r in test if r["target_month"] != "2025-12"], model) for model in MODELS},
                    chosen_vs_benchmarks={model: paired_test(test, chosen, model) for model in ("causal_majority", "flat")},
                    interval=dict(n=len(scored_intervals), covered=covered, coverage=covered / len(scored_intervals) if scored_intervals else None,
                                  nominal_coverage=0.8, caveat="Empirical rolling residual interval; serial dependence and regional revisions affect coverage."),
                    predictions=test), latest=latest,
                caution="Retrospective pseudo-real-time study. Verified dates mask values until release, but revised mirror data and archived readings do not reconstruct every information vintage. No prospective accuracy claim.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "result.json")
    args = parser.parse_args()
    contract = json.loads((ROOT / "CONTRACT.json").read_text(encoding="utf-8"))
    result = experiment(load(), contract)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"selected": result["selected_model"], "test": result["test"]["scores"], "latest": result["latest"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
