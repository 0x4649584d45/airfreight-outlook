"""Offline release check. From the repository root: python verify.py [--upstream]."""
import argparse
import csv
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = sys.executable
SUITES = ("app", "decision", "experiment", "magnitude", "outlook", "regional",
          "route_search/chile_history", "route_search/chile_model",
          "route_search/shanghai_experiment", "route_search/shanghai_factors",
          "route_search/shanghai_weekly", "upstream/pipeline")


def run(*args, cwd=ROOT):
    proc = subprocess.run([PY, "-B", *map(str, args)], cwd=cwd, capture_output=True,
                          encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING":"utf-8",
                          "PYTHONDONTWRITEBYTECODE":"1"})
    if proc.returncode:
        raise SystemExit(proc.stdout + proc.stderr)
    return proc.stdout + proc.stderr


def compare(x, y, path="$"):
    if isinstance(x, dict) and isinstance(y, dict) and x.keys() == y.keys():
        for k in x: compare(x[k], y[k], path+"."+k)
    elif isinstance(x, list) and isinstance(y, list) and len(x)==len(y):
        for i, (a, b) in enumerate(zip(x, y)): compare(a,b,f"{path}[{i}]")
    elif isinstance(x,float) and isinstance(y,(float,int)) and math.isclose(x,y,rel_tol=1e-9,abs_tol=1e-10):
        return
    elif x != y:
        raise AssertionError("Reproduction mismatch: "+path)


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8-sig"))


def csv_rows(p):
    with Path(p).open(encoding="utf-8-sig",newline="") as f: return list(csv.DictReader(f))


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--upstream",action="store_true");a=ap.parse_args()
    total=0
    for suite in (*SUITES, *(("upstream/tests",) if a.upstream else ())):
        cwd=ROOT/"upstream" if suite.startswith("upstream/") else ROOT
        result=run("-m","unittest","discover","-s",ROOT/suite,"-p","test_*.py",cwd=cwd)
        n=int(re.search(r"Ran (\d+) tests?",result)[1])
        if not n: raise AssertionError(suite+" contains no tests")
        total+=n
        print(f"{suite}: {n} passed",flush=True)
    with tempfile.TemporaryDirectory() as work:
        d=Path(work); out=d/"replayed.json"
        for program,options,ref in [
            ("decision/freeze.py",("upstream",),"decision/inputs.json"),
            ("decision/replay.py",(),"decision/result.json"),
            ("magnitude/forecast.py",(),"magnitude/result.json"),
            ("experiment/run.py",(),"experiment/result.json"),
        ]:
            run(program,*options,"--output",out)
            compare(read(ROOT/ref),read(out))
        run("route_search/chile_model/model.py","--data",ROOT/"route_search/chile_history/monthly.csv",
            "--out",d/"chile","--target","2026-12")
        official=ROOT/"route_search/chile_model/frozen_2026-11-30"
        for n in ("forecast.json","metrics.json"): compare(read(official/n),read(d/"chile"/n))
        for n in ("development.csv","recent.csv"):
            left,right=csv_rows(official/n),csv_rows(d/"chile"/n)
            if len(left)!=len(right): raise AssertionError(n)
            def number(v):
                try: return float(v)
                except (ValueError,TypeError): return v
            for l,r in zip(left,right): compare({k:number(v) for k,v in l.items()},{k:number(v) for k,v in r.items()},n)
        run("route_search/shanghai_experiment/weekly.py","replay","--as-of","2026-11-30T10:00:00+08:00","--out",d/"weekly.json")
        compare(read(ROOT/"route_search/shanghai_experiment/readiness.json"),read(d/"weekly.json"))
        run("route_search/shanghai_weekly/ledger.py","coverage","--output",d/"coverage.csv")
        compare(csv_rows(ROOT/"route_search/shanghai_weekly/coverage.csv"),csv_rows(d/"coverage.csv"))
        if a.upstream:
            run("-m","research.run","--as-of","2026-11-10","--out",d/"original-research.json",cwd=ROOT/"upstream")
            compare(read(ROOT/"upstream/research/results.json"),read(d/"original-research.json"))
            run("pipeline/audit_market.py",cwd=ROOT/"upstream")
    print(f"{total} tests passed; frozen results reproduced.")


if __name__=="__main__": main()
