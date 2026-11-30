"""Fetch 2019–23 export archives and official field dictionaries from saved CKAN metadata."""
import argparse
import json
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parent / 'chile'))
from get_months import MONTHS, download_one


def entries(year):
    path = BASE / f'catalog-{year}.json'
    data = json.loads(path.read_text(encoding='utf-8-sig'))['result']
    if data['license_id'] != 'odc-by':
        raise ValueError((year, data['license_id']))
    months = {}; dictionaries = []
    for r in data['resources']:
        name = r['name'].lower().strip().rstrip('.')
        m = re.fullmatch(r'exportaciones\s+([a-z]+)\s+' + str(year), name)
        if not m and name != 'metadata exportaciones':
            continue
        url = urlparse(r['url']); ext = Path(url.path).suffix.lower()
        if (url.scheme, url.hostname) != ('https', 'datos.gob.cl') or ext not in ('.xlsx', '.rar', '.zip'):
            raise ValueError(r['url'])
        if not m:
            dictionaries.append(r); continue
        idx = MONTHS.index(m[1])+1
        if idx in months: raise ValueError((year,idx))
        months[idx] = r
    if len(dictionaries) != 1 or len(months) != 12:
        raise ValueError((year,list(months),len(dictionaries)))
    return dictionaries[0], months


if __name__ == '__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('--sample',action='store_true');a=p.parse_args()
    jobs=[]
    for year in range(2019,2024):
        schema,months=entries(year)
        jobs.append((BASE/f'{year}-schema.xlsx',schema))
        for m,r in sorted(months.items()):
            if a.sample and m!=1: continue
            jobs.append((a.cache/f'{year}-{m:02}{Path(urlparse(r["url"]).path).suffix.lower()}',r))
    def fetch(job):
        for attempt in range(4):
            try:
                download_one(job); return None
            except subprocess.CalledProcessError as error:
                if attempt==3 or error.returncode not in (6,7,18,28,35,52,55,56):
                    return f'{job[0].name}: curl {error.returncode}'
                time.sleep(1+attempt)
    with ThreadPoolExecutor(max_workers=3) as pool:
        failed=[err for err in pool.map(fetch,jobs) if err]
    if failed: raise SystemExit('; '.join(failed))
