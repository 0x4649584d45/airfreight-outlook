"""Stage a contiguous update from official monthly Census ZIPs; uses only stdlib.

Example: python pipeline/refresh_census.py --start 2025-03 --end 2025-05
Provide --local-zips DIRECTORY to use already downloaded IMDBYYMM.ZIP files.
Success writes a new candidate directory; failure leaves the shipped snapshot alone.
"""
from __future__ import annotations
import argparse, collections, csv, datetime, hashlib, json, os, re, shutil, subprocess, tempfile, zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
COUNTRY="5700"
def periods(first,last):
    if not all(re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", v) for v in (first,last)) or last < first:
        raise ValueError("Use YYYY-MM, with start <= end")
    y,m=map(int,first.split("-"))
    while (p:=f"{y:04d}-{m:02d}")<=last:
        yield p
        y,m=(y+1,1) if m==12 else (y,m+1)

def parse(archive,period):
    with zipfile.ZipFile(archive) as z:
        members={Path(n.replace("\\","/")).name.upper():n for n in z.namelist()}
        with z.open(members["IMP_CTY.TXT"]) as f: country=[r for r in f if r[:4]==COUNTRY.encode()]
        if len(country)!=1: raise ValueError("expected a single China country row")
        [r]=country; date=period.replace("-","").encode()
        if r[34:40]!=date: raise ValueError("wrong country reference month")
        control=(int(r[205:220]),int(r[190:205]))
        groups=collections.defaultdict(lambda:[0,0]); count=0
        with z.open(members["IMP_DETL.TXT"]) as f:
            for r in f:
                if r[10:14]!=COUNTRY.encode(): continue
                if r[22:28]!=date: raise ValueError("wrong detail reference month")
                hs=r[0:2].decode("ascii")
                if not hs.isdigit() or not 1<=int(hs)<=99: raise ValueError("invalid HS chapter")
                groups[hs][0]+=int(r[253:268]); groups[hs][1]+=int(r[238:253]); count+=1
        if not groups or control[1]<=0 or tuple(map(sum,zip(*groups.values())))!=control:
            raise ValueError("China air charges/weight do not reconcile to independent country total")
    return groups,control,count

def read_csv(path):
    with path.open(encoding="utf-8-sig",newline="") as f: return list(csv.DictReader(f))

def write_csv(path,rows):
    with path.open("w",encoding="utf8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n");w.writeheader();w.writerows(rows)

def refresh(start,end,local_zips=None,base=None,output=None):
    base=Path(base or ROOT/"data"); requested=list(periods(start,end))
    target=Path(output or ROOT/"runtime"/f"census-{start}-{end}")
    if target.exists(): raise FileExistsError(f"Choose a new candidate directory: {target}")
    market={r["month"]:r for r in read_csv(base/"market.csv")}
    hs=collections.defaultdict(list)
    for r in read_csv(base/"hs2.csv"): hs[r["month"]].append(r)
    candidate_months=set(market)|set(requested)
    if set(periods(min(candidate_months),max(candidate_months)))!=candidate_months:
        raise ValueError("requested period would leave an unobserved gap")
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmpdir:
        tmp=Path(tmpdir); out=tmp/"ready"; out.mkdir()
        receipts={r["month"]:r for r in read_csv(base/"census_manifest.csv")} if (base/"census_manifest.csv").exists() else {}
        for p in requested:
            year,mo=p.split("-"); name=f"IMDB{year[2:]}{mo}.ZIP"
            url=f"https://www.census.gov/trade/downloads/{year}/Merch/im_m/{name}"
            path=Path(local_zips)/name if local_zips else tmp/name
            if not local_zips:
                subprocess.run(["curl","--fail","--location","--silent","--show-error","--retry","2",
                                "--max-time","600",url,"--output",str(path)],check=True)
            groups,(cost,weight),count=parse(path,p)
            with path.open("rb") as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
            receipts[p]=dict(month=p,archive_url=url,sha256=digest,archive_bytes=path.stat().st_size,
                             china_detail_records=count)
            market[p]=dict(month=p,cost_usd_kg=f"{cost/weight:.10f}",air_charges_usd=cost,air_weight_kg=weight)
            hs[p]=[dict(month=p,hs2=h,air_charges_usd=v[0],air_weight_kg=v[1]) for h,v in sorted(groups.items())]
            if not local_zips: path.unlink()
        write_csv(out/"market.csv",[market[p] for p in sorted(market)])
        write_csv(out/"hs2.csv",[r for p in sorted(hs) for r in hs[p]])
        write_csv(out/"census_manifest.csv",[receipts[p] for p in sorted(receipts)])
        for filename in ("schott_manifest.csv","external.csv"):
            if (base/filename).exists(): shutil.copyfile(base/filename,out/filename)
        (out/"refresh.json").write_text(json.dumps({"source":"Census IMDB","retrieved_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "replaced_months":requested,"catalog":"https://www.census.gov/foreign-trade/data/dataproducts.html",
            "active_source":"census_manifest.csv overrides overlapping schott_manifest.csv rows",
            "next":"Rebuild external data, research and serving artifacts before publication."},indent=2),encoding="utf8")
        os.rename(out,target)
    print(f"Verified candidate: {target}")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start",required=True);parser.add_argument("--end",required=True)
    parser.add_argument("--local-zips",type=Path);parser.add_argument("--base",type=Path)
    parser.add_argument("--output",type=Path);refresh(**vars(parser.parse_args()))
