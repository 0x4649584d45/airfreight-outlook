"""Monthly CN->US nonstop segment supply, source-native T-100 ALL CARRIERS. Pinned public mirror."""
import argparse,concurrent.futures as cf,csv,hashlib,os,shutil,tempfile,urllib.request
from pathlib import Path
import duckdb
ROOT=Path(__file__).resolve().parents[1]
COMMIT='52aa3d888dabe6a38e799064dc28627bc0d68f92'
BASE=f'https://raw.githubusercontent.com/Unison-Consulting-Inc/AirportData/{COMMIT}/t100_seg/'
def get(year):
    work=ROOT/'.cache/t100';work.mkdir(parents=True,exist_ok=True);p=work/f'{year}.parquet';url=BASE+f't100_seg_{year}.parquet'
    if not p.exists():
        for attempt in range(3):
            try:
                with urllib.request.urlopen(url,timeout=90) as r,p.with_suffix('.tmp').open('wb') as w:shutil.copyfileobj(r,w,1024*1024)
                p.with_suffix('.tmp').replace(p);break
            except OSError:
                if attempt==2:raise
    with duckdb.connect() as con:
        rows=con.execute("""select YEAR,MONTH, sum(DEPARTURES_PERFORMED),sum(FREIGHT)*0.45359237,
        sum(case when AIRCRAFT_CONFIG=2 then PAYLOAD end)*0.45359237,
        sum(case when AIRCRAFT_CONFIG=2 then DEPARTURES_PERFORMED end),sum(SEATS)
        from read_parquet(?) where ORIGIN_COUNTRY='CN' and DEST_COUNTRY='US' and YEAR=?
        group by YEAR, MONTH order by YEAR,MONTH""",[str(p),year]).fetchall()
    if not rows:raise ValueError('Expected CN-US segments: '+str(year))
    with p.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
    return [(f'{y}-{m:02}',int(n),round(f),round(cap),int(cn),int(seats)) for y,m,n,f,cap,cn,seats in rows],(year,url,digest)
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--first',type=int,default=2010);parser.add_argument('--last',type=int,default=2026);a=parser.parse_args()
    with cf.ThreadPoolExecutor(4) as pool:pairs=list(pool.map(get,range(a.first,a.last+1)))
    for name,header,lst in [('capacity.csv',['month','departures','freight_kg','freighter_payload_kg','freighter_departures','offered_seats'],[v for rows,_ in pairs for v in rows]),('capacity_manifest.csv',['year','url','sha256'],[p for _,p in pairs])]:
        path=ROOT/'data'/name;pending=path.with_suffix('.pending')
        with pending.open('w',encoding='utf-8',newline='') as f:w=csv.writer(f);w.writerow(header);w.writerows(lst)
        pending.replace(path);print(name,len(lst))
if __name__=='__main__':main()
