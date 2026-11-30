"""Rebuild 2019–2026 DUS vintages with the same shipment cohort as the original 33-month series."""
import argparse
import csv
import hashlib
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from fetch import BASE, entries
sys.path.insert(0, str(BASE.parent / 'chile'))
from build_monthly import aggregate, csv_items, header
from get_months import read_catalog


def verify_original(original_rows, rebuilt):
    """Every frozen month must still exist, with identical values and provenance."""
    by_month = {}
    for row in rebuilt:
        month = row['reference_month']
        if month in by_month:
            raise ValueError(f'Duplicate month in rebuilt data: {month}')
        by_month[month] = {key: str(value) for key, value in row.items()}
    for old in original_rows:
        month = old['reference_month']
        if month not in by_month:
            raise ValueError(f'Frozen month missing from rebuilt data: {month}')
        new = by_month[month]
        diff = [key for key in sorted(old.keys() | new.keys()) if old.get(key) != new.get(key)]
        if diff:
            raise ValueError(f'Frozen month {month} differs: {", ".join(diff)}. '
                             'Check for an official source revision or a data-processing change.')


def build(cache, unrar, out, catalog_2026=None):
    prev=set(); result=[]; original=BASE.parent/'chile'
    if catalog_2026 is not None and out.resolve() in {(BASE/'monthly.csv').resolve(), (original/'monthly.csv').resolve()}:
        raise ValueError('Use --output to select a new monthly table for the refreshed catalogue')
    for year in range(2019, 2027):
        folder=BASE if year<=2023 else original
        catalog=catalog_2026 if year==2026 and catalog_2026 is not None else folder/f'catalog-{year}.json'
        months=entries(year)[1] if year<=2023 else read_catalog(catalog,year)
        indices=header(folder/f'{year}-schema.xlsx')
        for m,r in sorted(months.items()):
            period=f'{year}-{m:02}'; path=cache/(period+Path(urlparse(r['url']).path).suffix.lower())
            if r.get('size') and path.stat().st_size!=r['size']: raise ValueError(path)
            days=[date.fromisoformat(r[k][:10]) for k in ('created','last_modified')]
            if max(days).strftime('%Y-%m')<=period: raise ValueError(('archive date',period,days))
            with csv_items(path,unrar) as lines: stats=aggregate(lines,indices,period,prev)
            if stats['eligible_acceptance_month_differs_from_archive_month']: raise ValueError(('different reference months',period,stats))
            result.append(dict(reference_month=period,catalog_created_at=r['created'],catalog_modified_at=r['last_modified'],conservative_known_on=max(days).isoformat(),**stats,source_url=r['url'],archive_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        print(year,len(months),flush=True)
    with (original/'monthly.csv').open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f); old=list(reader); cols=reader.fieldnames
    verify_original(old, result)
    with out.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=cols,lineterminator='\n');w.writeheader();w.writerows(result)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('--unrar',default='unrar')
    p.add_argument('--catalog-2026',type=Path,help='Read a separately saved 2026 CKAN catalogue; also supply a new --output path')
    p.add_argument('--output',type=Path,default=BASE/'monthly.csv');a=p.parse_args();build(a.cache,a.unrar,a.output,a.catalog_2026)
