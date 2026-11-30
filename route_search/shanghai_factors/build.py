"""Build dated Shanghai holiday and US Gulf jet-fuel features, offline."""
import argparse
import csv
import hashlib
import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
DAY = timedelta(days=1)
FIELDS = 'feature reference_week available_at value source_url evidence_sha256 rights_ref'.split()


def holiday_rows(notices):
    years = sorted(map(int, notices))
    holidays = set()
    for year in years:
        for lo, hi in notices[str(year)]['periods']:
            day = date.fromisoformat(f'{year}-{lo}')
            last = date.fromisoformat(f'{year}-{hi}')
            if last < day:
                raise ValueError((year, lo, hi))
            while day <= last:
                if day in holidays:
                    raise ValueError(f'Overlapping holiday: {day}')
                holidays.add(day)
                day += DAY
    start = date(years[0], 1, 1)
    week = start + ((-start.weekday()) % 7) * DAY
    while week + 6*DAY <= date(years[-1], 12, 31):
        days = [week + i*DAY for i in range(7)]
        docs = [notices[str(year)] for year in sorted({d.year for d in days}) if str(year) in notices]
        if len(docs) == len({d.year for d in days}):
            # For a year boundary, both published schedules are required.
            latest = max(docs, key=lambda item: item['available_at'])
            yield ('cn_holiday_days', week, latest['available_at'], sum(d in holidays for d in days),
                   latest['source_url'], latest['sha256'], 'State Council annual notices; both years identified in holidays.json')
        week += 7*DAY


def fuel_rows(path):
    sig = hashlib.sha256(path.read_bytes()).hexdigest()
    seen = {}
    with path.open(encoding='utf-8-sig', newline='') as stream:
        rows = sorted(csv.DictReader(stream), key=lambda r:(r['period_start_date'],r['realtime_start_date']))
    for r in rows:
        friday = date.fromisoformat(r['period_start_date'])
        vintage = date.fromisoformat(r['realtime_start_date'])
        if friday.weekday()!=4 or vintage<friday:
            raise ValueError((friday, vintage))
        raw = r['WJFUELUSGULF'].strip()
        value = Decimal(raw) if raw else None
        prev = seen.get(friday)
        if prev and (not prev[0] or date.fromisoformat(prev[0])+DAY != vintage):
            raise ValueError(f'Noncontiguous or ambiguous archived versions for {friday}')
        seen[friday] = (r['realtime_end_date'], value)
        if value is None or value <= 0:
            if prev and prev[1] is not None and prev[1] > 0:
                raise ValueError(f'Withdrawal of a positive price requires a missing-value version: {friday}')
            continue
        # End of the US Central date in a fixed UTC-6 offset: never early during daylight time.
        yield ('usg_jet_usd_gal', friday-4*DAY, f'{vintage}T23:59:59-06:00', raw,
               'https://alfred.stlouisfed.org/series/downloaddata?seid=WJFUELUSGULF',
               sig, 'ALFRED WJFUELUSGULF: Public Domain: Citation Requested; EIA Spot Prices')
    if any(end for end, _ in seen.values()):
        raise ValueError('A terminal bounded vintage must not be carried beyond its validity')


def build(out, fuel=HERE/'alfred_wjfuelusgulf.csv'):
    notices = json.loads((HERE/'holidays.json').read_text(encoding='utf8'))
    rows = [*fuel_rows(fuel), *holiday_rows(notices)]
    with out.open('w',encoding='utf8',newline='') as stream:
        w=csv.writer(stream, lineterminator='\n')
        w.writerow(FIELDS); w.writerows(rows)
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,default=HERE/'factors.csv')
    p.add_argument('--fuel',type=Path,default=HERE/'alfred_wjfuelusgulf.csv')
    a=p.parse_args()
    print(len(build(a.output,a.fuel)), 'factor versions')
