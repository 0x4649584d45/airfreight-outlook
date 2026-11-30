"""Audit departure weeks and record a manual source observation. Python standard library."""
import argparse
import csv
import hashlib
import json
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
CST = timezone(timedelta(hours=8))
WEEK = timedelta(weeks=1)


def week_start(day):
    return day - timedelta(days=day.weekday())


def cutoff(monday):
    if monday.weekday() != 0:
        raise ValueError("decision must be a Monday")
    return datetime.combine(monday, time(10), tzinfo=CST)


def coverage(doc):
    """Frozen retrospective audit, not a count of how many weeks the market published."""
    review = date.fromisoformat(doc["review_date"])
    end = week_start(review) - WEEK  # last entirely elapsed departure week
    items = doc["candidates"]
    for n in range(78):
        monday = end - (77 - n) * WEEK
        decision = monday - 2 * WEEK
        contexts = [r["id"] for r in items if r.get("context_week") == monday.isoformat()]
        releases = [r["id"] for r in items if r.get("published_on") and
                    week_start(date.fromisoformat(r["published_on"])) == monday]
        captures = [r["id"] for r in items if r.get("capture_on_reported") and
                    week_start(date.fromisoformat(r["capture_on_reported"])) == monday]
        yield dict(decision_cutoff=cutoff(decision).isoformat(timespec="minutes"),
                   departure_week=monday.isoformat(), departure_through=(monday + WEEK - timedelta(days=1)).isoformat(),
                   audit_date=doc["review_date"], capture_at_decision="not_observed",
                   target_buy_rate="not_verified",
                   context_from_same_reporting_week="|".join(contexts),
                   unrelated_to_target_week_documents_published="|".join(releases),
                   source_reported_quote_capture_only="|".join(captures))


def snapshot(decision, url, disposition, note, evidence, *, published_on=None,
             valid_until=None, quoted_departure_week=None, now=None):
    observed = datetime.now(CST) if now is None else now
    if observed.tzinfo is None:
        raise ValueError("observation needs a timezone")
    observed = observed.astimezone(CST)
    deadline = cutoff(decision)
    if observed.date() != decision:
        raise ValueError("a decision-day inspection must be performed on that Monday in Shanghai")
    source = urlsplit(url)
    if source.scheme != "https" or not source.hostname or source.username or source.password:
        raise ValueError("a public HTTPS source URL is required")
    if disposition not in ("candidate", "scope_mismatch", "no_matching_listing", "source_unavailable"):
        raise ValueError("unknown review disposition")
    if not note.strip() or (disposition != "source_unavailable" and evidence is None):
        raise ValueError("need a factual note and the observed local source file")
    if published_on and published_on > observed.date():
        raise ValueError("publication day is in the future")
    if published_on and valid_until and valid_until < published_on:
        raise ValueError("validity ends before publication")
    if quoted_departure_week and quoted_departure_week.weekday() != 0:
        raise ValueError("quoted departure week must be a Monday; omit if not established")
    iso = lambda d: d.isoformat() if d is not None else None
    return dict(spec_id="PVG-LAX-direct-general-500plus-fuel-security", source_url=url,
                recorded_at=observed.isoformat(timespec="seconds"), decision_cutoff=deadline.isoformat(timespec="minutes"),
                in_time_for_decision=observed <= deadline, planned_departure_week=iso(decision + 2*WEEK),
                source_published_on=iso(published_on), quoted_valid_until=iso(valid_until),
                quoted_departure_week=iso(quoted_departure_week), disposition=disposition, note=note,
                evidence_sha256=hashlib.sha256(evidence.read_bytes()).hexdigest() if evidence is not None else None)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("coverage"); c.add_argument("--output", type=Path, required=True)
    s = sub.add_parser("capture")
    s.add_argument("--decision", type=date.fromisoformat, required=True)
    for key in ("url", "disposition", "note"):
        s.add_argument("--"+key, required=True)
    s.add_argument("--evidence", type=Path)
    for key in ("published-on", "valid-until", "quoted-departure-week"):
        s.add_argument("--"+key, type=date.fromisoformat)
    s.add_argument("--out", type=Path, required=True, help="new JSON receipt")
    a = p.parse_args()
    if a.cmd == "coverage":
        rows = list(coverage(json.loads((HERE/"evidence.json").read_text(encoding="utf-8"))))
        with a.output.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader(); writer.writerows(rows)
    else:
        r = snapshot(a.decision, a.url, a.disposition, a.note, a.evidence, published_on=a.published_on,
                     valid_until=a.valid_until, quoted_departure_week=a.quoted_departure_week)
        with a.out.open("x", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False, indent=2)+"\n")
        print(r["recorded_at"], r["disposition"], a.out)


if __name__ == "__main__":
    main()
