"""Download public Chile DUS monthly export archives from a saved CKAN catalogue.

Usage: python get_months.py CATALOG_JSON CACHE_DIR YEAR
"""
import argparse
import concurrent.futures
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlparse

MONTHS='enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()


def read_catalog(catalog, year):
    data=json.loads(catalog.read_text(encoding='utf-8-sig'))['result']
    if data['license_id'] != 'odc-by':raise ValueError(data['license_id'])
    months={}
    for resource in data['resources']:
        url=resource['url']; name=resource['name'].lower().strip()
        m=re.fullmatch(r'exportaciones?\s+([a-z]+)\s+'+str(year),name)
        if not m:continue
        month=MONTHS.index(m[1])+1
        location=urlparse(url)
        if location.scheme!='https' or location.netloc!='datos.gob.cl' or not location.path.lower().endswith(('.rar','.zip')):raise ValueError(url)
        if month in months:raise ValueError((month,url))
        months[month]=resource
    return months


def download_one(pair):
    dest,r=pair
    size=r.get('size')
    if not dest.is_file() or (size and dest.stat().st_size!=size):
        dest.parent.mkdir(parents=True,exist_ok=True)
        t=dest.with_suffix(dest.suffix+'.part')
        curl=shutil.which('curl.exe') or shutil.which('curl')
        if not curl:raise RuntimeError('curl must be on PATH')
        subprocess.run([curl,'-fsSL','--retry','2','--max-time','240',r['url'],'-o',str(t)],check=True)
        if size and size!=t.stat().st_size:raise ValueError((t,t.stat().st_size,size))
        t.replace(dest)
    print(dest.name,dest.stat().st_size,hashlib.sha256(dest.read_bytes()).hexdigest(),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('catalog',type=Path);p.add_argument('cache',type=Path);p.add_argument('year',type=int);a=p.parse_args()
    todo=[(a.cache/f'{a.year}-{m:02}{Path(urlparse(r["url"]).path).suffix.lower()}',r) for m,r in read_catalog(a.catalog,a.year).items()]
    if not todo:raise ValueError('No DUS monthly archive matched')
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(download_one,todo))
