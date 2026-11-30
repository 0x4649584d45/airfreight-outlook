"""Resolve one registered judgment from a manually verified source observation."""
import argparse
import json
from datetime import date, timezone, timedelta, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlparse


ROOT = Path(__file__).resolve().parent
ISSUES = {"cn-2026-11": "2026-11-10.json", "hk-2026-12": "2026-11-23-hkg.json"}


def score(call, series, period, amount, published, url, today):
    if (series, period) != (call["series"], call["target_period"]):
        raise ValueError("序列或月份与预测不一致")
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in {"worldacd.com", "www.worldacd.com"} or parsed.path in {"", "/"}:
        raise ValueError("请填 WorldACD 原始发布页链接")
    if call.get("baseline_published") and not parsed.path.lower().endswith(".pdf"):
        raise ValueError("香港月度收益须核对月报原始 PDF")
    if not date.fromisoformat(call["first_possible_resolution"]) <= date.fromisoformat(published) <= today:
        raise ValueError("发布日期须在目标月结束之后、当前日期或之前")
    x = Decimal(amount)
    if not x.is_finite() or x <= 0:
        raise ValueError("价格应为有限正数")
    b = Decimal(call["baseline_usd_per_kg"])
    delta100 = (x - b) * 100
    threshold = b * Decimal(call["band_pct"])
    direction = "up" if delta100 > threshold else "down" if delta100 < -threshold else "flat"
    result = dict(id=call["id"], series=series, period=period, actual_usd_per_kg=str(x),
                change_pct=str(round(delta100 / b, 3)), actual_direction=direction,
                call=call["call"], hit=direction == call["call"], published=published, source=url)
    if "reference_call" in call:
        result.update(reference_call=call["reference_call"],
                      reference_hit=direction == call["reference_call"])
    return result


def write_receipt(result, folder):
    folder.mkdir(exist_ok=True)
    path = folder / (result["id"] + ".json")
    with path.open("x", encoding="utf-8") as f:
        f.write(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    return path


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--issue", choices=ISSUES, default="cn-2026-11")
    p.add_argument("--record", action="store_true", help="在人工核实发布者、范围和原文后，另存首份回执；已有回执不可覆盖。")
    for arg in ("series", "period", "amount", "published", "url"):
        p.add_argument("--" + arg, required=True)
    args = p.parse_args()
    params = vars(args).copy()
    call = json.loads((ROOT / ISSUES[params.pop("issue")]).read_text("utf-8"))
    record = params.pop("record")
    try:
        result = score(call, **params, today=datetime.now(timezone(timedelta(hours=8))).date())
        if record:
            write_receipt(result, ROOT / "receipts")
        print(json.dumps(result, indent=2))
    except (ValueError, InvalidOperation, FileExistsError) as exc:
        p.error(str(exc))
