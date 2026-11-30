"""Leakage-aware, one calendar month ahead of time, Chile DUS freight research. Stdlib."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from statistics import mean, median


HERE = Path(__file__).resolve().parent
RECENT_START, RECENT_END = '2025-10', '2026-09'
MODELS = ('last', 'mean3', 'year_ago', 'ridge', 'ridge_cohort')
RIDGE, MIN_TRAIN = 8.0, 8


@dataclass(frozen=True)
class Row:
    month: str
    known: date
    value: float
    digest: str
    kg_per_declaration: float
    largest_freight_share: float


def load(path):
    rows = []
    with Path(path).open(encoding='utf-8-sig', newline='') as file:
        for rec in csv.DictReader(file):
            m = rec['reference_month']
            known = date.fromisoformat(rec['conservative_known_on'])
            raw_date = max(rec[k][:10] for k in ('catalog_created_at', 'catalog_modified_at'))
            if known.isoformat() != raw_date or known.strftime('%Y-%m') <= m:
                raise ValueError(f'{m}: invalid catalogue availability')
            val = float(rec['usd_per_gross_kg'])
            expected = float(rec['freight_usd']) / float(rec['gross_kg'])
            if not (expected > 0 and math.isfinite(val) and val > 0 and abs(val-expected) <= 6e-7):
                raise ValueError(f'{m}: price does not reconcile')
            if (rec['incoterm_code'], rec['currency_code']) != ('9','13'):
                raise ValueError(f'{m}: inconsistent cohort')
            digest = rec['archive_sha256']
            if len(digest) != 64 or any(c not in '0123456789abcdefABCDEF' for c in digest):
                raise ValueError(f'{m}: missing archive hash')
            kg_per_decl=float(rec['gross_kg'])/int(rec['declarations_eligible'])
            share=float(rec['max_single_declaration_freight_share'])
            if not (kg_per_decl>0 and 0 < share <= 1):
                raise ValueError(f'{m}: invalid cohort aggregates')
            rows.append(Row(m, known, val, digest, kg_per_decl, share))
    rows.sort(key=lambda r:r.month)
    if len(set(r.month for r in rows)) != len(rows):
        raise ValueError('Duplicate reference month')
    return rows


def cutoff(target):
    return date.fromisoformat(target+'-01') - timedelta(days=1)


def gap(month, prior):
    return 12*(int(month[:4])-int(prior[:4])) + int(month[5:])-int(prior[5:])


def visible(rows, target):
    return sorted((r for r in rows if r.month < target and r.known < cutoff(target)),
                  key=lambda r:r.month)


def features(rows, target):
    history = visible(rows, target)
    if len(history) < 3:
        return None
    anchor = mean(r.value for r in history[-3:])
    month = int(target[5:]); angle = 2*math.pi*(month-1)/12
    x = (math.log(history[-1].value / anchor), math.sin(angle), math.cos(angle),
         math.log(history[-1].kg_per_declaration/mean(r.kg_per_declaration for r in history[-3:])),
         history[-1].largest_freight_share-mean(r.largest_freight_share for r in history[-3:]))
    return anchor, x, history


def solve(a, b):
    mat = [list(row)+[v] for row,v in zip(a,b)]
    n=len(mat)
    for i in range(n):
        pivot = max(range(i,n), key=lambda j:abs(mat[j][i]))
        mat[i],mat[pivot] = mat[pivot],mat[i]
        div=mat[i][i]
        if abs(div)<1e-12:
            raise ValueError('singular fit')
        mat[i]=[v/div for v in mat[i]]
        for j in range(n):
            if j!=i:
                factor=mat[j][i]
                mat[j]=[x-factor*y for x,y in zip(mat[j],mat[i])]
    return [row[-1] for row in mat]


def fit_predict(rows, target):
    f=features(rows,target)
    if f is None:
        return None
    anchor,x,known=f
    train=[]
    for label in known:
        past=features(rows,label.month)
        if past:
            a, xx, _=past
            train.append((xx, math.log(label.value/a)))
    if len(train)<MIN_TRAIN:
        return None
    def predict(dim):
        means=[mean(xi[i] for xi,_ in train) for i in range(dim)]
        sds=[math.sqrt(mean((xi[i]-means[i])**2 for xi,_ in train)) for i in range(dim)]
        def vector(values):
            return [1.] + [(v-m)/s if s>1e-10 else 0. for v,m,s in zip(values,means,sds)]
        zz=[(vector(values),y) for values,y in train]
        gram=[[sum(xi[i]*xi[j] for xi,_ in zz)+(RIDGE if i==j else 0) for j in range(dim+1)] for i in range(dim+1)]
        rhs=[sum(xi[i]*y for xi,y in zz) for i in range(dim+1)]
        beta=solve(gram,rhs)
        contributions=[v*b for v,b in zip(vector(x),beta)]
        log_adj=sum(contributions)
        names=['intercept','last_vs_mean3_log','month_sin','month_cos','unit_weight_log_deviation','largest_freight_share_deviation']
        return anchor*math.exp(log_adj), {'feature_order':names[:dim+1],'standardized_coefficients':beta,
                    'training_feature_means':means,'training_feature_sds':sds,'forecast_log_components':contributions,
                    'forecast_log_adjustment':log_adj}
    expected,base_fit=predict(3)
    alternative,cohort_fit=predict(5)
    yr=int(target[:4]); prior=f'{yr-1:04d}-{target[5:]}'
    return {
        'as_of':str(cutoff(target)), 'target':target, 'latest_known_month':known[-1].month,
        'latest_known_on':str(known[-1].known), 'known_count':len(known),'training_count':len(train),
        'gap_calendar_months':gap(target,known[-1].month),
        'mean3_months':[r.month for r in known[-3:]],
        'mean3_input_prices':[r.value for r in known[-3:]],
        'prices':{'last':known[-1].value,'mean3':anchor,
                  'year_ago':next((r.value for r in known if r.month==prior),None),
                  'ridge':expected,'ridge_cohort':alternative},
        'ridge_fit':base_fit,'exploratory_cohort_fit':cohort_fit,
    }


def evaluate(rows, start=None, end=RECENT_END):
    out=[]
    for row in rows:
        if (start and row.month<start) or row.month>end:
            continue
        pack=fit_predict(rows,row.month)
        if pack is None or pack['prices']['year_ago'] is None:
            continue
        last=pack['prices']['last']
        for method in MODELS:
            pred=pack['prices'][method]
            out.append({'target':row.month, 'as_of':pack['as_of'], 'latest_known_month':pack['latest_known_month'],
                        'latest_known_on':pack['latest_known_on'],'known_count':pack['known_count'],'gap_calendar_months':pack['gap_calendar_months'],
                        'ridge_training_count':pack['training_count'],'method':method,
                        'latest_price':last, 'predicted':pred, 'actual':row.value,'actual_known_on':str(row.known),
                        'predicted_change_pct':(pred/last-1)*100,'actual_change_pct':(row.value/last-1)*100,
                        'absolute_error':abs(pred-row.value),'change_error_pp':abs(pred-row.value)/last*100})
    return out


def metrics(log):
    output={}
    for method in MODELS:
        subset=[row for row in log if row['method']==method]
        if not subset:
            continue
        errors=[row['absolute_error'] for row in subset]
        worst=max(subset,key=lambda row:row['absolute_error'])
        output[method]={'n':len(subset),'mae':mean(errors),'median_abs_error':median(errors),
                        'rmse':math.sqrt(mean(e*e for e in errors)),
                        'change_mae_pp':mean(row['change_error_pp'] for row in subset),
                        'worst_month':worst['target'],'worst_abs_error':worst['absolute_error']}
    return output


def challenge(log):
    e={(row['target'],row['method']):row['absolute_error'] for row in log}
    targets=sorted({m for m,_ in e})
    if len(targets)!=12:
        raise ValueError(f'Need 12 common test months, obtained {len(targets)}')
    wins=sum(e[m,'ridge']<e[m,'mean3'] for m in targets)
    m=metrics(log)
    return ('ridge' if wins>=7 and m['ridge']['mae']<m['mean3']['mae'] else 'mean3',wins)


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save_json(path, obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n', encoding='utf-8')


def write_csv(path, log):
    if not log:
        return
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(log[0]),lineterminator='\n');w.writeheader();w.writerows(log)


def run(path, out, target):
    if target <= RECENT_END:
        raise ValueError('Forecast target must follow the retrospective comparison period')
    rows=load(path)
    block=evaluate(rows,RECENT_START,RECENT_END)
    not_yet=sorted({row['target'] for row in block if date.fromisoformat(row['actual_known_on']) >= cutoff(target)})
    if not_yet:
        raise ValueError(f'Cannot select a model as of {cutoff(target)}: selection-window actuals not yet released for {not_yet}')
    early=evaluate(rows,end='2025-09')
    short=evaluate([r for r in rows if r.month>='2024-01'],RECENT_START,RECENT_END)
    chosen,wins=challenge(block)
    forecast=fit_predict(rows,target)
    if forecast is None:
        raise ValueError('Insufficient forecast history')
    forecast.update({'selected':chosen,'unit':'USD per gross kg','series':'Chile DUS, Santiago to Miami unloading, DDP/USD',
                     'target_metric':'sum of declared freight divided by sum of gross kg',
                     'change_reference':'latest published price before as_of; not a change against previous calendar month',
                     'predicted_change_pct':{k:(p/forecast['prices']['last']-1)*100 if p is not None else None for k,p in forecast['prices'].items()},
                     'absolute_change_usd_per_gross_kg':{k:p-forecast['prices']['last'] if p is not None else None for k,p in forecast['prices'].items()},
                     'visible_rows_sha256':hashlib.sha256(json.dumps([(r.month,str(r.known),r.value,r.digest,r.kg_per_declaration,r.largest_freight_share) for r in visible(rows,target)],separators=(',',':')).encode()).hexdigest(),
                     'source_file_sha256':file_hash(path),'protocol_sha256':file_hash(HERE/'PROTOCOL.md'),
                     'cohort_protocol_sha256':file_hash(HERE/'COHORT_EXPERIMENT.md'),'score_status':'pending'})
    summary={'recent_reference_months':[RECENT_START,RECENT_END],'recent':metrics(block),'early':metrics(early),
             'early_first':early[0]['target'] if early else None, 'early_last':early[-1]['target'] if early else None,
             'recent_only_2024_forward_history':metrics(short),'ridge_months_beating_mean3':wins,'selected':chosen,
             'recent_per_information_gap':{str(g):metrics([r for r in block if r['gap_calendar_months']==g])
                                          for g in sorted({r['gap_calendar_months'] for r in block})}}
    out.mkdir(parents=True,exist_ok=True)
    write_csv(out/'recent.csv',block);write_csv(out/'development.csv',early)
    save_json(out/'metrics.json',summary);save_json(out/'forecast.json',forecast)
    return summary,forecast


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    extended=HERE.parent/'chile_history'/'monthly.csv'
    parser.add_argument('--data',type=Path,default=extended if extended.exists() else HERE.parent/'chile'/'monthly.csv')
    parser.add_argument('--out',type=Path,required=True,help='Use a new/working directory; the dated record is immutable.')
    parser.add_argument('--target',default='2026-12')
    a=parser.parse_args()
    if a.out.resolve() == (HERE/'frozen_2026-11-30').resolve() and any(a.out.glob('*')):
        raise SystemExit('Dated forecast already frozen. Reproduce in another directory.')
    summary,forecast=run(a.data,a.out,a.target)
    print(json.dumps({'selected':forecast['selected'],'latest_known':forecast['latest_known_month'],
                      'price':forecast['prices'][forecast['selected']],'change_pct':forecast['predicted_change_pct'][forecast['selected']],
                      'mae':{k:round(v['mae'],4) for k,v in summary['recent'].items()},
                      'ridge_wins':summary['ridge_months_beating_mean3']},ensure_ascii=False))
