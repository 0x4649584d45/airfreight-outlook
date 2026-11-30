"""Acquire BLS official observations via DBnomics and ECB daily FX via Frankfurter.
Preserves EIA jet fuel column from the frozen monthly EIA HTML table.
Run from repository root. Dates after the requested cutoff are discarded."""
import argparse,csv,json,statistics
from html.parser import HTMLParser
from datetime import date
from pathlib import Path
from urllib.request import urlopen
ROOT=Path(__file__).resolve().parents[1]
BLS='https://api.db.nomics.world/v22/series/BLS/ei/EIUIC1312?observations=1'
EIA='https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=EER_EPJK_PF4_RGC_DPG&f=M'
class EiaTable(HTMLParser):
    def __init__(self):
        super().__init__(); self.cells=[]; self.cell=None; self.values={}
    def handle_starttag(self,tag,attrs):
        if tag=='tr': self.cells=[]
        if tag in ('td','th'): self.cell=[]
    def handle_data(self,data):
        if self.cell is not None:self.cell.append(data)
    def handle_endtag(self,tag):
        if tag in ('td','th') and self.cell is not None:
            self.cells.append(''.join(self.cell).strip());self.cell=None
        if tag=='tr' and len(self.cells)==13 and len(self.cells[0])==4 and self.cells[0].isdigit():
            for i,s in enumerate(self.cells[1:],1):
                try:v=float(s)
                except ValueError:continue
                if v>0:self.values[f'{self.cells[0]}-{i:02d}']=v
def read(url):
    with urlopen(url,timeout=45) as f: return json.load(f)
def main():
    p=argparse.ArgumentParser(); p.add_argument('--through',default='2026-10'); p.add_argument('--refresh-jet',action='store_true'); args=p.parse_args()
    end=date.fromisoformat(args.through+'-01')
    from calendar import monthrange
    end=end.replace(day=monthrange(end.year,end.month)[1]).isoformat()
    path=ROOT/'data/external.csv'
    with path.open(encoding='utf-8-sig') as f: rows={r['month']:r for r in csv.DictReader(f)}
    if args.refresh_jet:
        with urlopen(EIA,timeout=45) as f: raw=f.read().decode('utf-8',errors='replace')
        table=EiaTable();table.feed(raw)
        if len(table.values)<300:raise ValueError('Changed EIA source layout')
        for mo,v in table.values.items():
            if '2010-01'<=mo<=args.through:rows.setdefault(mo,{'month':mo})['jet_usd_gal']=v
    b=read(BLS)['series']['docs'][0]
    for mo,v in zip(b['period'],b['value']):
        if mo in rows and isinstance(v,(float,int)): rows[mo]['asia_inbound_index']=v
    fx=read('https://api.frankfurter.dev/v1/2010-01-01..'+end+'?base=USD&symbols=CNY')['rates']
    groups={}
    for day,rr in fx.items(): groups.setdefault(day[:7],[]).append(rr['CNY'])
    for mo,vs in groups.items():
        if mo in rows: rows[mo]['cny_per_usd']=round(statistics.mean(vs),6)
    staged=path.with_suffix('.pending')
    with staged.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['month','jet_usd_gal','asia_inbound_index','cny_per_usd']);w.writeheader();w.writerows(rows[k] for k in sorted(rows))
    staged.replace(path)
    print('BLS monthly values:',sum(bool(r.get('asia_inbound_index')) for r in rows.values()),'FX months:',len(groups))
if __name__=='__main__':main()
