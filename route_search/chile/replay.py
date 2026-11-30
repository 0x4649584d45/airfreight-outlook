"""Month-start forecasts based only on the versions already released in the DUS catalogue."""

import csv
from datetime import date
from decimal import Decimal as D
from pathlib import Path
from statistics import mean


def main():
    base = Path(__file__).parent
    with (base / 'monthly.csv').open(encoding='utf-8-sig', newline='') as f:
        rows = sorted(csv.DictReader(f), key=lambda r: r['reference_month'])
    dates = [date.fromisoformat(r['reference_month'] + '-01') for r in rows]
    if len(set(dates)) != len(rows):
        raise ValueError('Repeated reference month')
    known = [date.fromisoformat(r['conservative_known_on']) for r in rows]
    prices = [D(r['usd_per_gross_kg']) for r in rows]
    for r, m, d, price in zip(rows, dates, known, prices):
        if d.strftime('%Y-%m') <= m.strftime('%Y-%m') or not price.is_finite() or price <= 0:
            raise ValueError((m, d, price))
        if abs(D(r['freight_usd']) / D(r['gross_kg']) - price) > D('0.0001'):
            raise ValueError(f'Rate does not reconcile for {m}')
    months = [(date(2025, m, 1)) for m in (10, 11, 12)] + [date(2026, m, 1) for m in range(1, 10)]
    result = []
    for m in months:
        if m not in dates:
            raise ValueError(f'Missing test target: {m}')
        pool = [i for i in range(len(rows)) if dates[i] < m and known[i] < m]
        if len(pool) < 3:
            raise ValueError(f'Fewer than three released months at {m}')
        i = pool[-1]
        truth, last = prices[dates.index(m)], prices[i]
        trailing = mean(prices[j] for j in pool[-3:])
        prior_year = m.replace(year=m.year - 1)
        seasonal = next((prices[j] for j in pool if dates[j] == prior_year), None)
        result.append((m, dates[i], known[i], truth, last, trailing, seasonal))
    print('decision_date,latest_known_reference_month,latest_known_published_on,actual_usd_per_gross_kg,last_known,mean_last_3,same_month_prior_year')
    for m, last_m, last_d, y, p, q, season in result:
        s = '' if season is None else f'{season:.6f}'
        print(f'{m},{last_m:%Y-%m},{last_d},{y:.6f},{p:.6f},{q:.6f},{s}')
    for label, ix in [('last_known', 4), ('mean_last_3', 5), ('same_month_prior_year', 6)]:
        if any(t[ix] is None for t in result):
            print(f'{label}: omitted; not all twelve target months have a released comparison')
            continue
        # Relative change is measured from the last actually known level at each decision.
        mae = mean(abs(t[ix] - t[3]) for t in result)
        change_mae = mean(100 * abs(t[ix] - t[3]) / t[4] for t in result)
        print(f'{label}: n={len(result)}, MAE={mae:.4f} USD/gross kg, change MAE={change_mae:.2f} percentage points')


if __name__ == '__main__':
    main()
