"""Local, read-only executive outlook. Start from any cwd: python app/server.py."""
import argparse
import html
import json
import math
import re
import sys
from decimal import InvalidOperation
from datetime import date, datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

APP = Path(__file__).resolve().parent
ROOT = APP.parent
sys.path.insert(0, str(ROOT))
from outlook.score import score
from magnitude.forecast import assess
CST = timezone(timedelta(hours=8))
ISSUE = "outlook/2026-11-10.json"
HKG = "outlook/2026-11-23-hkg.json"
MAGNITUDE = "magnitude/result.json"
FILES = {
    "/": ("app/index.html", "text/html"),
    "/app.css": ("app/app.css", "text/css"),
    "/app.js": ("app/app.js", "text/javascript"),
    "/route-study.html": ("app/route-study.html", "text/html"),
    "/route-study.js": ("app/route-study.js", "text/javascript"),
    "/lock-card.html": ("app/lock-card.html", "text/html"),
    "/lock-card.css": ("app/lock-card.css", "text/css"),
    "/lock-card.js": ("app/lock-card.js", "text/javascript"),
    "/outlook/": ("outlook/index.html", "text/html"),
    "/outlook/index.html": ("outlook/index.html", "text/html"),
}
for name in (
    ISSUE, HKG, "data/lane_access.json", "experiment/result.json", "experiment/CONTRACT.json",
    "experiment/inputs/PROVENANCE.json", "experiment/README.md", "decision/result.json",
    "decision/README.md", "docs/HKG_CASE.md", "docs/LANE_ACCESS_2026-11-23.md",
    "route_search/shanghai_weekly/README.md", MAGNITUDE, "magnitude/README.md", "docs/MAGNITUDE_SOURCES.md", "regional/README.md", "regional/result.json",
    "route_search/chile_model/frozen_2026-11-30/forecast.json",
    "route_search/chile_model/frozen_2026-11-30/metrics.json",
):
    FILES["/" + name] = (name, "application/json" if name.endswith(".json") else "text/plain")


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8-sig"))


def lock_card_records(folder, clock):
    """Expose only dated, frozen records matching the project's local procurement series."""
    paths = sorted((folder / "registered").glob("forecast-????????.json"))
    if not paths:
        return {}
    from route_search.shanghai_experiment import weekly as w
    try:
        quotes, series = w.load_quotes(folder / "prices.csv")
    except (OSError, ValueError, TypeError, KeyError):
        return {}
    out = {}
    for path in paths:
        try:
            r = json.loads(path.read_text(encoding="utf-8-sig"))
            at, registered = w.moment(r["decision_at"]), w.moment(r["registered_at"])
            d = at.date()
            start = d + 2*w.W
            if (path.name != "forecast-"+d.strftime("%Y%m%d")+".json" or at != w.cut(d) or d.weekday()
                    or registered.date() != d or not at <= registered <= clock
                    or r["target_start"] != str(start) or r["target_end"] != str(start+timedelta(days=6))
                    or r.get("status") != "pending" or r.get("simulation") or r["protocol"] != "PVG-LAX-W2-v1"
                    or r["spec_id"] != w.SPEC or (r["series_id"],r["price_type"]) != series
                    or r["price_type"] not in w.TYPES or r["selected"] not in ("last","mean4",*w.MODELS)):
                continue
            # A named commercial series and a baseline actually visible at the original cutoff.
            base_week = w.monday(r["base_weeks"][0])
            known = w.information(quotes, {f:{} for f in w.FACTORS}, start)
            def numeric(x):
                if isinstance(x,bool) or not isinstance(x,(float,int)) or not math.isfinite(x):
                    raise ValueError("not a finite number")
                return float(x)
            p, base = numeric(r["predictions"][r["selected"]]), numeric(r["base_price"])
            ref, pct = numeric(r["predictions"]["last"]), numeric(r["change_pct"])
            if (min(base,p)<=0 or not known or known["weeks"] != r["base_weeks"] or known["last"] != base or ref != base
                    or not math.isclose(pct,(p/base-1)*100,abs_tol=1e-8)):
                continue
            h = r["historical_comparison"]
            mae, last_mae = numeric(h["selected_mae"]), numeric(h["last_mae"])
            if h["target_weeks"] != w.TEST_WEEKS or h["min_train_weeks"] != w.MIN_TRAIN or min(mae,last_mae) < 0 or h["unit"] != "CNY/chargeable kg":
                continue
            out[str(d)] = dict(start=str(start),end=r["target_end"],series=r["series_id"],kind=r["price_type"],
                               registered=registered.isoformat(), base_week=str(base_week), base=base,
                               point=p,pct=pct,mae=mae,last_mae=last_mae,n=h["target_weeks"])
        except (OSError, UnicodeError, ValueError, OverflowError, ArithmeticError, TypeError, KeyError, IndexError, AttributeError):
            continue
    return out


def lock_card_html():
    records = lock_card_records(ROOT/"route_search/shanghai_experiment", datetime.now(CST))
    payload = html.escape(json.dumps(records,ensure_ascii=True,allow_nan=False),quote=False)
    return (APP/"lock-card.html").read_text(encoding="utf-8").replace(
        '<template id="weeklyRecords">{}</template>', '<template id="weeklyRecords">'+payload+'</template>').encode("utf-8")


def monthly_status(call, today):
    issue = date.fromisoformat(call["issue"])
    first = date.fromisoformat(call["first_possible_resolution"])
    return ("not_issued" if today < issue else
            "awaiting_actual" if today >= first else "within_target_period")


def observation(call, today):
    status = monthly_status(call, today)
    if status == "not_issued":
        return None
    receipt = ROOT / "outlook/receipts" / (call["id"] + ".json")
    resolved = None
    receipt_warning = False
    if receipt.exists() and status == "awaiting_actual":
        try:
            candidate = json.loads(receipt.read_text("utf-8-sig"))
            checked = score(call, candidate["series"], candidate["period"], candidate["actual_usd_per_kg"],
                            candidate["published"], candidate["source"], today)
            if all(candidate.get(k) == v for k, v in checked.items()):
                resolved = checked
            else:
                receipt_warning = True
        except (OSError, KeyError, ValueError, TypeError, AttributeError, InvalidOperation):
            receipt_warning = True
    return {"record": call, "status": "resolved" if resolved else status,
            "receipt": resolved, "receipt_warning": receipt_warning,
            "age_days": (today - date.fromisoformat(call["issue"])).days}


def magnitude_observation(record, hk, today):
    if today < date.fromisoformat(record["issue"]):
        return None
    due = today >= date.fromisoformat(record["earliest_resolution"])
    resolved = None
    receipt = hk.get("receipt") if hk and due and hk["status"] == "resolved" else None
    if receipt:
        try:
            outcome = assess(record, receipt, today)
            resolved = dict(actual=outcome["actual_usd_per_kg"], error=outcome["signed_error"]["half_recent_change"],
                            absolute_error=outcome["absolute_error"]["half_recent_change"],
                            benchmark_absolute_error=outcome["absolute_error"]["flat"], source=outcome["source"])
        except (ValueError, TypeError, KeyError, InvalidOperation):
            pass
    return dict(record=record, status="resolved" if resolved else "awaiting_actual" if due else "pending",
                realized=resolved)


def snapshot(today=None):
    today = today or datetime.now(CST).date()
    call = read_json(ISSUE)
    output = dict(viewed_on=today.isoformat(), china=observation(call, today),
                  hong_kong=observation(read_json(HKG), today) if (ROOT / HKG).exists() else None)
    output["magnitude"] = (magnitude_observation(read_json(MAGNITUDE), output["hong_kong"], today)
                           if (ROOT / MAGNITUDE).is_file() else None)
    for key, path in (("access", "data/lane_access.json"), ("replay", "decision/result.json")):
        output[key] = read_json(path) if (ROOT / path).is_file() else None
    return output


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        route = urlsplit(self.path).path
        if route == "/api/outlook":
            try:
                data = json.dumps(snapshot(), ensure_ascii=False, allow_nan=False).encode("utf-8")
            except (OSError, ValueError, KeyError, TypeError):
                self.send_error(503, "Evidence snapshot unavailable")
                return
            mime = "application/json"
        elif route == "/lock-card.html":
            data, mime = lock_card_html(), "text/html"
        elif route in FILES:
            name, mime = FILES[route]
            try:
                data = (ROOT / name).read_bytes()
            except FileNotFoundError:
                self.send_error(404)
                return
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--open", action="store_true", help="启动成功后，在默认浏览器中打开本地经营页")
    args = p.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as httpd:
        print(f"中美空运经营展望：http://127.0.0.1:{httpd.server_port}/ （Ctrl+C 结束）", flush=True)
        if args.open:
            import webbrowser
            webbrowser.open(f"http://127.0.0.1:{httpd.server_port}/")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
