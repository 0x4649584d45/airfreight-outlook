"""Rebuild China-origin US import air-cost statistics from Schott's Census archive.

Requires Python 3.11+, pandas, numpy, curl on PATH; curl honors HTTPS_PROXY.
Intermediate ZIPs are temporary. Completed month aggregates are restartable.
"""
from __future__ import annotations
import argparse, base64, collections, concurrent.futures, csv, hashlib, json, os, re
import shutil, subprocess, tempfile, time, zipfile
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache" / "schott"
MONTHLY = ("hd8s8eu14h16k8lak7a3e/AC-J2-g95mnsNsUc8817uyw","gnq0bvj7j4nzvyn8uvrlsjr8a")
ANNUAL = ("gils8ufhyscw19mxonq14/AAn1ifBo9rlFL9hEBrncPSU","w1pxu93lfmrx8a7bq5zuhhej5")
BASE = "https://www.dropbox.com/scl/fo/"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/142.0.0.0 Safari/537.36"

def curl(url, dest, max_bytes, browser=False):
    cmd = ["curl", "--fail", "--silent", "--show-error", "--location", "--retry", "2",
           "--retry-all-errors", "--max-time", "240", "--max-filesize", str(max_bytes)]
    if browser: cmd += ["--user-agent", UA]
    subprocess.run(cmd + [url, "--output", str(dest)], check=True)

def fetch_dta(url, target):
    # Author's December .dta files can exceed 500 MB. Keep verified partial transfers
    # outside the temporary working directory so a timeout can resume, not restart.
    for attempt in range(4):
        proc=subprocess.run(["curl","--fail","--silent","--show-error","--location","--max-time","1800",
                             "--continue-at","-","--output",str(target),url])
        if proc.returncode==0: return
        if attempt<3: time.sleep(3)
    raise RuntimeError(f"download failed; retry to resume: {target}")

def resolve(year, month, target):
    path, key = ANNUAL if month == 12 else MONTHLY
    name = f"imp_detl_{year}_{month}n." + ("dta" if month == 12 else "zip")
    preview = f"{BASE}{path}?dl=0&rlkey={key}&preview={name}"
    curl(preview, target, 2_000_000, browser=True)
    pattern = re.compile(re.escape((BASE + path.split("/")[0] + "/").encode()) +
                         rb"[a-zA-Z0-9_-]+/" + re.escape(name.encode()) +
                         re.escape(f"?dl=0&rlkey={key}".encode()))
    for token in re.findall(rb'[a-zA-Z0-9+/=]{100,}', target.read_bytes()):
        if len(token) % 4: continue
        decoded = base64.b64decode(token)
        match = pattern.search(decoded)
        if match: return match[0].decode().replace("dl=0", "dl=1")
    raise RuntimeError(f"{name}: no public download link resolved")

def aggregate(zip_path, year, month, scratch):
    columns = ["commodity","cty_code","year","month","air_cha_mo","air_wgt_mo"]
    groups = collections.defaultdict(lambda: [0,0])
    count = 0
    if zipfile.is_zipfile(zip_path):
        with zipfile.ZipFile(zip_path) as z:
            [member] = [n for n in z.namelist() if n.endswith(".dta")]
            with z.open(member) as src, scratch.open("wb") as dst: shutil.copyfileobj(src,dst)
    else:
        scratch = zip_path
    with pd.read_stata(scratch,columns=columns,chunksize=100_000,convert_categoricals=False) as chunks:
        for data in chunks:
            rows = data.loc[data["cty_code"].eq(5700)].copy()
            if rows.empty: continue
            if not (rows.year.eq(year) & rows.month.eq(month)).all(): raise ValueError("record month mismatch")
            if not np.isfinite(rows[columns].to_numpy()).all(): raise ValueError("missing or infinite data")
            if not ((rows[columns] % 1) == 0).all().all(): raise ValueError("expected integer units")
            rows = rows.astype({k:"int64" for k in columns})
            rows["hs2"] = rows.commodity // 100000000
            if not rows.hs2.between(1,99).all(): raise ValueError("invalid HTS")
            for hs, pair in rows.groupby("hs2")[["air_cha_mo","air_wgt_mo"]].sum().iterrows():
                groups[f"{hs:02d}"][0] += int(pair.air_cha_mo)
                groups[f"{hs:02d}"][1] += int(pair.air_wgt_mo)
            count += len(rows)
    if not groups or sum(v[1] for v in groups.values()) <= 0: raise ValueError("no air weight")
    return dict(sorted(groups.items())), count

def fetch(month):
    year, mo = map(int,month.split("-"))
    cached = CACHE / f"{month}.json"
    if cached.is_file(): return json.loads(cached.read_text())
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
        tmp = Path(tmp)
        url = resolve(year,mo,tmp/"index.html")
        archive = CACHE/f"{month}.partial.dta" if mo==12 else tmp/"source.zip"
        if mo==12: fetch_dta(url,archive)
        else: curl(url, archive, 450_000_000)
        with archive.open("rb") as f: digest = hashlib.file_digest(f,"sha256").hexdigest()
        groups, count = aggregate(archive,year,mo,tmp/"source.dta")
        result = dict(month=month,archive_url=url,sha256=digest,archive_bytes=archive.stat().st_size,
                      china_detail_records=count,hs2=groups)
        cached.with_suffix(".tmp").write_text(json.dumps(result,sort_keys=True))
        cached.with_suffix(".tmp").replace(cached)
        if mo==12: archive.unlink()
        print(month, "ok", count, flush=True)
        return result

def export(records, out=None):
    out = Path(out or ROOT/"data")
    out.mkdir(parents=True,exist_ok=True)
    records = sorted(records,key=lambda r:r["month"])
    months=[r["month"] for r in records]
    if not months or months != [str(i) for i in pd.period_range(months[0],months[-1],freq="M")]:
        raise ValueError("gap or duplicate in requested export")
    if (out/"market.csv").exists():
        with (out/"market.csv").open(encoding="utf-8-sig",newline="") as f:
            if not {r["month"] for r in csv.DictReader(f)}.issubset(months):
                raise ValueError("Would remove existing months: select a fresh --output directory for a subset.")
    if (out/"schott_manifest.csv").exists():
        with (out/"schott_manifest.csv").open(encoding="utf-8-sig",newline="") as f:
            pinned={r["month"]:r["sha256"] for r in csv.DictReader(f)}
        for r in records:
            if r["month"] in pinned and r["sha256"]!=pinned[r["month"]]:
                raise ValueError(f"Revision at {r['month']}: compare in a separate --output directory.")
    def write(name,columns,rows):
        with (out/name).with_suffix(".tmp").open("w",encoding="utf8",newline="") as f:
            writer=csv.writer(f,lineterminator="\n");writer.writerow(columns);writer.writerows(rows)
        (out/name).with_suffix(".tmp").replace(out/name)
    market=[]; hs=[]; manifest=[]
    for r in records:
        c,w=map(sum,zip(*r["hs2"].values()))
        market.append([r["month"],f"{c/w:.10f}",c,w])
        hs.extend([r["month"],k,*v] for k,v in r["hs2"].items())
        manifest.append([r[k] for k in ("month","archive_url","sha256","archive_bytes","china_detail_records")])
    write("market.csv",["month","cost_usd_kg","air_charges_usd","air_weight_kg"],market)
    write("hs2.csv",["month","hs2","air_charges_usd","air_weight_kg"],hs)
    write("schott_manifest.csv",["month","archive_url","sha256","archive_bytes","china_detail_records"],manifest)

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--start",default="2010-01");parser.add_argument("--end",default="2025-02")
    parser.add_argument("--workers",type=int,default=3)
    parser.add_argument("--output",type=Path,default=ROOT/"data")
    args=parser.parse_args()
    months=[str(p) for p in pd.period_range(args.start,args.end,freq="M")]
    if not months: raise ValueError("empty month range")
    CACHE.mkdir(parents=True,exist_ok=True)
    failed=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures={pool.submit(fetch,m):m for m in months}
        for future in concurrent.futures.as_completed(futures):
            try: future.result()
            except Exception as exc:
                failed.append(futures[future]); print(futures[future],repr(exc),flush=True)
    if failed: raise SystemExit(f"Missing months: {sorted(failed)}; rerun to resume.")
    export([json.loads((CACHE/f"{m}.json").read_text()) for m in months],args.output)
