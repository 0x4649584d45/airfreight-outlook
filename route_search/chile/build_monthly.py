"""Aggregate customs-declared freight for SCL to Miami: positive freight and gross
kg, DDP, USD-denominated sale. Keep only aggregate outputs in this directory.
Run: python build_monthly.py CACHE --unrar "C:/Program Files/WinRAR/UnRAR.exe"
"""
import argparse
from contextlib import contextmanager
import csv
from datetime import datetime
from decimal import Decimal
import hashlib
import io
from pathlib import Path
import subprocess
from urllib.parse import urlparse
from xml.etree import ElementTree as ET
import zipfile

from get_months import read_catalog

ROOT=Path(__file__).resolve().parent
ROUTE=('992','AEROP.A.M.BENITEZ','4','141','MIAMI','225','U.S.A.')
ROUTE_FIELDS='PUERTOEMB GLOSAPUERTOEMB VIATRANSPORTE PUERTODESEMB GLOSAPUERTODESEMB PAISDESTINO GLOSAPAISDESTINO'.split()
ID='FECHAACEPT NUMEROIDENT ADUANA TIPOOPERACION'.split()
VALUES='MONEDA CLAUSULAVENTA PESOBRUTOTOTAL VALORFLETE'.split()
MONEY=Decimal('.000001')


def header(path):
    if not path.is_file():
        import json
        return json.loads(path.with_name(path.name.replace("-schema.xlsx","-fields.json")).read_text("utf-8"))
    ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with zipfile.ZipFile(path) as z:
        strings=[''.join(e.itertext()).strip() for e in ET.fromstring(z.read('xl/sharedStrings.xml'))]
        sheet=ET.fromstring(z.read('xl/worksheets/sheet2.xml'))
        rows=sheet.findall('.//m:row',ns)
        labels=[strings[int(c.findtext('m:v',None,ns))] for c in rows[1] if c.get('t')=='s']
    if len(set(labels))!=len(labels) or labels[:4]!=ID:raise ValueError(f'Unexpected published dictionary: {path}')
    return {name:labels.index(name) for name in ROUTE_FIELDS+ID+VALUES}


@contextmanager
def csv_items(path,unrar):
    if path.suffix.lower()=='.zip':
        with zipfile.ZipFile(path) as z:
            files=[f for f in z.namelist() if f.lower().endswith('.txt')]
            if len(files)!=1:raise ValueError(files)
            with z.open(files[0]) as b:yield csv.reader(io.TextIOWrapper(b,encoding='latin1'),delimiter=';',quoting=csv.QUOTE_NONE)
    else:
        proc=subprocess.Popen([unrar,'p','-inul',str(path)],stdout=subprocess.PIPE)
        try:
            with proc.stdout as b:yield csv.reader(io.TextIOWrapper(b,encoding='latin1'),delimiter=';',quoting=csv.QUOTE_NONE)
        finally:
            if proc.wait()!=0:raise RuntimeError(f'UnRAR could not read all records in {path}')


def aggregate(rows,indices,period,prior):
    id_i=[indices[f] for f in ID]; route_i=[indices[f] for f in ROUTE_FIELDS]; value_i=[indices[f] for f in VALUES]
    seen={}; conflicts=set(); item_count=0; malformed=0; short_with_date=0
    for row in rows:
        if len(row)<=max(value_i):
            malformed+=1
            try:
                if row:
                    datetime.strptime(row[0],'%d%m%Y');short_with_date+=1
                    if all(i>=len(row) or row[i].strip()==v for i,v in zip(route_i,ROUTE)):
                        raise RuntimeError(f'Incomplete record may belong to the route: {period}')
            except ValueError:pass
            continue
        if row[route_i[0]].strip()!=ROUTE[0] or tuple(row[i].strip() for i in route_i)!=ROUTE:continue
        item_count+=1
        key=tuple(row[i].strip() for i in id_i)
        value=tuple(row[i].strip() for i in value_i)
        if key in seen and seen[key]!=value:conflicts.add(key)
        seen[key]=value
    if not seen:raise ValueError(f'No matching route in {period}')
    overlapping=set(seen)&prior; prior.update(seen)
    freight=Decimal(0);kg=Decimal(0);eligible=0;selected_terms=0;accept_outside=0;biggest_f=biggest_w=Decimal(0)
    for key,(currency,terms,weight,fee) in seen.items():
        if key in conflicts or key in overlapping:continue
        if terms!='9' or currency!='13':continue
        selected_terms+=1
        w=Decimal(weight.replace(',','.') or '0');f=Decimal(fee.replace(',','.') or '0')
        if w<=0 or f<=0:continue
        eligible+=1;kg+=w;freight+=f
        biggest_f=max(biggest_f,f);biggest_w=max(biggest_w,w)
        d=key[0]
        if len(d)!=8 or f'{d[4:]}-{d[2:4]}'!=period:accept_outside+=1
    if not eligible or kg<=0:raise ValueError(f'No positive observations: {period}')
    return {'declarations_all':len(seen),'declarations_eligible':eligible,'freight_usd':str(freight),'gross_kg':str(kg),'usd_per_gross_kg':str((freight/kg).quantize(MONEY)), 'incoterm_code':'9','currency_code':'13','route_item_rows':item_count,'ddp_usd_declarations_before_amount_filter':selected_terms,'conflicting_declaration_keys_excluded':len(conflicts),'declaration_keys_seen_in_an_earlier_archive':len(overlapping),'eligible_acceptance_month_differs_from_archive_month':accept_outside,'max_single_declaration_freight_share':str((biggest_f/freight).quantize(MONEY)), 'max_single_declaration_weight_share':str((biggest_w/kg).quantize(MONEY)), 'short_lines_in_full_file':malformed,'short_lines_starting_with_valid_date':short_with_date}


def run(cache,years,unrar,output):
    rows=[];prior=set()
    for y in sorted(years):
        indices=header(ROOT/f'{y}-schema.xlsx')
        for month,r in sorted(read_catalog(ROOT/f'catalog-{y}.json',y).items()):
            period=f'{y}-{month:02}';date=max(r['created'][:10],r['last_modified'][:10]);extension=Path(urlparse(r['url']).path).suffix.lower()
            path=cache/f'{period}{extension}'
            if path.stat().st_size!=r['size']:raise ValueError(f'Unverified resource length: {path}')
            with csv_items(path,unrar) as items:stats=aggregate(items,indices,period,prior)
            rows.append({'reference_month':period,'catalog_created_at':r['created'],'catalog_modified_at':r['last_modified'],'conservative_known_on':date,**stats,'source_url':r['url'],'archive_sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
    with output.open('w',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('cache',type=Path);parser.add_argument('--years',type=int,nargs='+',default=[2024,2025,2026]);parser.add_argument('--unrar',default='unrar');parser.add_argument('--output',type=Path,default=ROOT/'monthly.csv');a=parser.parse_args();run(a.cache,a.years,a.unrar,a.output)
