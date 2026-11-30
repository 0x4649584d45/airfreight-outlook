"""Shanghai wholesale procurement replay; standard-library only, offline."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from statistics import fmean
from urllib.parse import urlparse

BASE = Path(__file__).resolve().parent
SH = timezone(timedelta(hours=8))  # Contemporary Shanghai, no DST.
W = timedelta(weeks=1)
SPEC = 'PVG-LAX-direct-general-500plus-fuel-security'
TYPES = ('weekly_spot_booked_buy_mean', 'week_start_firm_spot_buy_offer')
FACTORS = ('usg_jet_usd_gal', 'cn_holiday_days', 'pvg_lax_direct_flights')
MODELS = {'ridge_price': (), 'ridge_fuel': (FACTORS[0],), 'ridge_holidays': (FACTORS[1],),
          'ridge_fuel_holidays': FACTORS[:2], 'ridge_plus_capacity': FACTORS}
MIN_TRAIN, TEST_WEEKS = 52, 26


def moment(value):
    d = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if d.tzinfo is None:
        raise ValueError('Timestamp needs timezone; use documented local end-of-day if only date is known')
    return d.astimezone(SH)


def monday(value):
    day = date.fromisoformat(value)
    if day.weekday(): raise ValueError('departure/reference week must begin on Monday')
    return day


def cut(day):
    return datetime.combine(day, time(10), SH)


def num(value, positive=True):
    n = float(value)
    if not math.isfinite(n) or (positive and n <= 0): raise ValueError('Invalid numeric input')
    return n


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def evidence(r):
    url = urlparse(r['source_url'])
    if url.scheme != 'https' or not url.netloc or not re.fullmatch('[a-fA-F0-9]{64}', r['evidence_sha256']) or not r['rights_ref'].strip():
        raise ValueError('Missing evidence URL, SHA-256 or reviewed permission reference')


def csv_rows(path, required):
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if not required <= set(reader.fieldnames or ()): raise ValueError(f'Incomplete CSV schema: {path}')
        for r in reader:
            evidence(r)
            yield r


@dataclass(frozen=True)
class Quote:
    week: date
    known: datetime
    price: float
    sha: str
    kg: float | None
    until: datetime | None = None
    offered_at: datetime | None = None


def load_quotes(path, lock=False):
    by_week = {}; series = set()
    for r in csv_rows(path, {'series_id','spec_id','buyer_role','departure_week','available_at','price_type','source_url','evidence_sha256','rights_ref','cny_per_chargeable_kg','firm_kg','valid_until'}):
        s = r['series_id'].strip(); kind = r['price_type']
        if not s or r['spec_id'] != SPEC or r['buyer_role'] != 'freight_forwarder' or kind not in (('firm_forward_lock',) if lock else TYPES):
            raise ValueError('Wrong series, procurement role, price type or specification')
        week = monday(r['departure_week']); known = moment(r['available_at'])
        price = num(r['cny_per_chargeable_kg'])
        kg = num(r['firm_kg']) if r['firm_kg'].strip() else None
        until = moment(r['valid_until']) if r['valid_until'].strip() else None
        offered_at = known
        if kind == TYPES[0]:
            if until is not None or kg is not None or known < datetime.combine(week+W, time(), SH): raise ValueError('Incomplete booking week or firm terms on a weekly mean')
        if kind == TYPES[1]:
            if until is None or kg is None or kg<500 or not (known<=cut(week)<=until):
                raise ValueError('Firm spot must be issued and still bookable at the target Monday 10:00')
            # Its realized benchmark is observed at 10:00, even for a 09:30 offer.
            known=cut(week)
        if lock and (kg is None or kg < 500 or until is None or until < known): raise ValueError('Invalid firm forward lock')
        series.add((s,kind))
        versions = by_week.setdefault(week, [])
        if any(q.known == known for q in versions): raise ValueError('Duplicate timestamp in a single weekly series')
        versions.append(Quote(week, known, price, r['evidence_sha256'], kg, until, offered_at))
    if len(series)>1: raise ValueError('Different providers or weekly measures require separate inputs')
    return {w:sorted(rows,key=lambda r:r.known) for w,rows in sorted(by_week.items())}, next(iter(series),(None,None))


def load_factors(path):
    series = {name:{} for name in FACTORS}
    if path is None: return series
    for r in csv_rows(path, {'feature','reference_week','available_at','value','source_url','evidence_sha256','rights_ref'}):
        key=r['feature']; w=monday(r['reference_week']); known=moment(r['available_at']); val=num(r['value'],False)
        if key not in FACTORS or (key==FACTORS[0] and (val<=0 or known.date()<w)) or (key!=FACTORS[0] and (not val.is_integer() or val<0)) or (key==FACTORS[1] and val>7):
            raise ValueError('Invalid factor type, units or week')
        vals=series[key].setdefault(w, [])
        if any(d==known for d,_ in vals):raise ValueError('Duplicate factor vintage')
        vals.append((known,val)); vals.sort()
    return series


def fact_at(series, week, at):
    return next((v for d,v in reversed(series.get(week, ())) if d<=at), None)


def factor_values(factors,target):
    decision=target-2*W; at=cut(decision)
    fs={key:fact_at(factors[key],target,at) for key in FACTORS[1:]}
    jet=factors[FACTORS[0]]; fs[FACTORS[0]]=None
    for k in range(4):
        w=decision-k*W; newest=fact_at(jet,w,at)
        if newest is not None:
            old=fact_at(jet,w-4*W,at)
            if old is not None: fs[FACTORS[0]]=math.log(newest/old)
            break
    return fs


def information(quotes, factors, target):
    decision=target-2*W; at=cut(decision)
    chosen=[]
    for k in range(6):
        cols=quotes.get(decision-k*W, ())
        q=next((row for row in reversed(cols) if row.known<=at),None)
        if q is not None: chosen.append(q)
    if len(chosen)<4 or (decision-chosen[0].week).days>14: return None
    chosen=chosen[:4]
    last=chosen[0].price; avg=fmean(q.price for q in chosen)
    fs=factor_values(factors,target)
    return dict(last=last,mean4=avg,weeks=[str(x.week) for x in chosen],x=math.log(last/avg),factors=fs)


def ridge(data, now):
    x,y=zip(*data); n=len(x); d=len(now)
    center=[fmean(r[j] for r in x) for j in range(d)]
    scale=[math.sqrt(fmean((r[j]-center[j])**2 for r in x)) or 1 for j in range(d)]
    def normalize(row): return [1]+[(u-c)/s for u,c,s in zip(row,center,scale)]
    xx=[normalize(r) for r in x]; z=normalize(now); d+=1
    mat=[[sum(r[i]*r[j] for r in xx)+(8 if i==j else 0) for j in range(d)]+[sum(r[i]*v for r,v in zip(xx,y))] for i in range(d)]
    for i in range(d):
        j=max(range(i,d),key=lambda j:abs(mat[j][i])); mat[i],mat[j]=mat[j],mat[i]
        den=mat[i][i]; mat[i]=[v/den for v in mat[i]]
        for j in range(d):
            if j!=i:
                k=mat[j][i];mat[j]=[a-k*b for a,b in zip(mat[j],mat[i])]
    return sum(float(a)*row[-1] for a,row in zip(z,mat))


class Experiment:
    def __init__(self, quotes, series, factors, locks=None):
        self.q,self.series,self.f,self.locks=quotes,series,factors,locks or {}
        self.features={}

    def info(self,target):
        if target not in self.features:self.features[target]=information(self.q,self.f,target)
        return self.features[target]

    def predict(self,target):
        at=cut(target-2*W); obs=self.info(target); counts={k:0 for k in MODELS}
        out={}
        if obs is None:return out,counts
        out.update(last=obs['last'],mean4=obs['mean4'])
        train=[(self.info(w),vals[0].price) for w,vals in self.q.items() if w<target and vals[0].known<=at and self.info(w)]
        for key,extra in MODELS.items():
            def row(o):
                v=[o['x']]+[o['factors'][f] for f in extra]
                return tuple(v) if all(a is not None for a in v) else None
            data=[(row(p),math.log(label/p['last'])) for p,label in train if row(p) is not None]
            counts[key]=len(data); x=row(obs)
            if len(data)>=MIN_TRAIN and x is not None:
                out[key]=obs['last']*math.exp(ridge(data,x))
        return out,counts

    def replay(self,asof):
        this_monday=asof.date()-timedelta(days=asof.weekday()); decision=this_monday if cut(this_monday)<=asof else this_monday-W
        eligible=[w for w,vals in self.q.items() if vals[0].known<=cut(decision)]
        rows=[]
        for target in reversed(sorted(eligible)):
            pred,counts=self.predict(target)
            if 'ridge_price' not in pred:continue
            q=self.q[target][0]
            rows.append(dict(target_week=str(target),decision_at=cut(target-2*W).isoformat(),actual=q.price,
                             actual_first_available=q.known.isoformat(),actual_sha256=q.sha,predictions=pred,
                             training_weeks=counts,base=self.info(target)['last'],base_weeks=self.info(target)['weeks']))
            if len(rows)==TEST_WEEKS:break
        rows.reverse()
        current_target=decision+2*W; now,counts=self.predict(current_target)
        res=dict(protocol='PVG-LAX-W2-v1',as_of=asof.isoformat(),series_id=self.series[0],price_type=self.series[1],
                 spec_id=SPEC,eligible_price_weeks=len(eligible),decision_at=cut(decision).isoformat(),
                 target_start=str(current_target),target_end=str(current_target+timedelta(days=6)),
                 train_min=MIN_TRAIN,test_min=TEST_WEEKS,trainable_now=counts,common_scored_weeks=len(rows),
                 status='insufficient_history',simulation=False,point_cny_per_chargeable_kg=None,
                 factor_input_weeks_as_of_decision={k:sum(fact_at(v,w,cut(decision)) is not None for w in v) for k,v in self.f.items()},
                 usable_factors_for_current_target=[k for k,v in factor_values(self.f,current_target).items() if v is not None])
        if eligible:
            start=date.fromisoformat(rows[0]['target_week']) if len(rows)==TEST_WEEKS else min(eligible)
            end=max(eligible);scored={r['target_week'] for r in rows}
            span=[start+i*W for i in range((end-start).days//7+1)]
            res['coverage']={'from':str(start),'through_last_visible_label':str(end),'calendar_weeks':len(span),
                             'weeks_without_visible_label':[str(w) for w in span if w not in eligible],
                             'observable_weeks_without_training_or_basis':[str(w) for w in span if w in eligible and str(w) not in scored]}
        if len(rows)<TEST_WEEKS:return res
        metrics={}
        for name in ['last','mean4',*MODELS]:
            shared=[r for r in rows if name in r['predictions']]
            if not shared:
                metrics[name]={'n':0};continue
            err=[r['predictions'][name]-r['actual'] for r in shared]
            peak=[(min(e,0),r['target_week']) for e,r in zip(err,shared) if int(r['target_week'][5:7])>=10]
            under=min(peak) if peak else None
            abs_err=list(map(abs,err))
            metrics[name]=dict(n=len(shared),mae=fmean(abs_err),bias=fmean(err),change_mae_pp=fmean(a/r['base']*100 for a,r in zip(abs_err,shared)),
                               max_abs_error=max(abs_err),worst_week=shared[abs_err.index(max(abs_err))]['target_week'],
                               peak_n=len(peak),peak_max_undercharge=None if not under else -under[0],peak_worst_week=None if not under or under[0]==0 else under[1],
                               same_weeks_last_mae=fmean(abs(r['predictions']['last']-r['actual']) for r in shared))
        contrasts={}
        for added,parent in (('ridge_fuel','ridge_price'),('ridge_holidays','ridge_price'),
                             ('ridge_fuel_holidays','ridge_fuel'),('ridge_fuel_holidays','ridge_holidays'),
                             ('ridge_plus_capacity','ridge_fuel_holidays')):
            same=[r for r in rows if added in r['predictions'] and parent in r['predictions']]
            change=fmean(abs(r['predictions'][added]-r['actual'])-abs(r['predictions'][parent]-r['actual']) for r in same) if same else None
            contrasts[f'{added}_vs_{parent}']={'n':len(same),'mae_difference_added_minus_parent':change}
        simple=min(('last','mean4'),key=lambda n:metrics[n]['mae'])
        def select(available):
            candidates=[simple] if simple in available else []
            for key in MODELS:
                m=metrics[key]
                if key in available and m['n']==TEST_WEEKS and m['peak_n'] and m['peak_max_undercharge']<=metrics[simple]['peak_max_undercharge'] and m['mae']<metrics[simple]['mae']:candidates.append(key)
            return min(candidates,key=lambda k:metrics[k]['mae']) if candidates else None
        chosen=select(now)
        res.update(status='ready' if chosen else 'replay_only_no_current_features',selected=chosen,metrics=metrics,paired_factor_contrasts=contrasts,folds=rows,
                   predictions=now,amount_unit='CNY/chargeable kg',point_cny_per_chargeable_kg=now.get(chosen),
                   cost_comparison=self.costs(rows))
        if chosen:
            res['base_weeks']=self.info(current_target)['weeks'];res['base_price']=now['last'];res['change_pct']=(now[chosen]/now['last']-1)*100
        return res

    def costs(self,rows):
        matches=[]
        if self.series[1]==TYPES[1]:
            for r in rows:
                w=date.fromisoformat(r['target_week']); at=cut(w-2*W); actual=self.q[w][0]
                if actual.known!=cut(w):continue
                ls=[q for q in self.locks.get(w,()) if q.known<=at<=q.until and q.kg==actual.kg]
                if not ls: continue
                lock=ls[-1]
                matches.append(dict(target_week=str(w),firm_kg=actual.kg,lock=lock.price,wait=actual.price,
                                    lock_available_at=lock.known.isoformat(),lock_valid_until=lock.until.isoformat(),
                                    wait_available_at=actual.offered_at.isoformat() if actual.offered_at else None,
                                    wait_valid_until=actual.until.isoformat() if actual.until else None,
                                    lock_evidence=lock.sha,wait_evidence=actual.sha,
                                    scenario_cost_minus_wait_cny={name:((lock.price-actual.price)*actual.kg if lock.price<=pred else 0.) for name,pred in r['predictions'].items()}))
        return dict(matched_firm_offers=len(matches),comparison_type='matched firm offers at a fixed volume; scenario only',rows=matches)


def export_new(path,data):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf-8') as f:
        json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False);f.write('\n')


def output_path(command, path, decision=None):
    registered=(BASE/'registered').resolve()
    expected=registered/f'forecast-{decision:%Y%m%d}.json' if command=='freeze' and decision is not None else None
    actual=Path(path).resolve() if path is not None else expected
    if actual and actual.is_relative_to(registered) and actual!=expected:
        raise ValueError('The registered folder only accepts forecast-YYYYMMDD.json from a real freeze for that Monday')
    return actual


def freeze(exp,decision,clock):
    clock=clock.astimezone(SH);at=cut(decision)
    if not (at<=clock and clock.date()==decision):
        raise ValueError('A forward record may only be written on its real Monday from 10:00 Shanghai; use replay for historical decisions')
    back=exp.replay(at)
    if back['status']!='ready':raise ValueError('No freeze: 52/26 gate or current inputs not met')
    keys='protocol spec_id series_id price_type decision_at target_start target_end selected predictions base_price base_weeks change_pct'.split()
    return {**{k:back[k] for k in keys},'registered_at':clock.isoformat(),'status':'pending',
            'historical_comparison':{'target_weeks':back['common_scored_weeks'],'min_train_weeks':MIN_TRAIN,
                                     'selected_mae':back['metrics'][back['selected']]['mae'],
                                     'last_mae':back['metrics']['last']['mae'],'unit':'CNY/chargeable kg'},
            'registration_delay_seconds':(clock-at).total_seconds(),
            'timing':'recorded_at_cutoff' if clock==at else 'recorded_after_cutoff_before_target'}


def score(frozen,exp,clock):
    clock=clock.astimezone(SH)
    if clock<moment(frozen['registered_at']):raise ValueError('Check predates registration')
    if frozen['protocol']!='PVG-LAX-W2-v1' or frozen['spec_id']!=SPEC or (frozen['series_id'],frozen['price_type'])!=exp.series:
        raise ValueError('Actuals must belong to the frozen series')
    target=monday(frozen['target_start'])
    rec={'checked_at':clock.isoformat(),'target_week':str(target),'series_id':exp.series[0],'status':'pending'}
    initial=exp.q.get(target,[])
    if not initial or initial[0].known>clock:return rec
    q=initial[0]; chosen=frozen['selected']; base=frozen['base_price']; p=frozen['predictions']
    rec.update(status='scored',actual=q.price,actual_available_at=q.known.isoformat(),actual_evidence_sha256=q.sha,
               actual_change_pct=(q.price/base-1)*100,selected=chosen,selected_abs_error=abs(p[chosen]-q.price),
               signed_errors={k:v-q.price for k,v in p.items()},amplitude_errors_pp={k:abs(v-q.price)/base*100 for k,v in p.items()})
    return rec


def cli():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['replay','freeze','score']);p.add_argument('--prices',type=Path,default=BASE/'prices.csv')
    p.add_argument('--locks',type=Path,default=BASE/'locks.csv');p.add_argument('--factors',type=Path,default=None)
    p.add_argument('--as-of',help='replay only; ISO timestamp with timezone');p.add_argument('--decision',help='freeze only; decision Monday YYYY-MM-DD')
    p.add_argument('--record',type=Path,help='frozen JSON to score');p.add_argument('--out',type=Path,help='new file; freeze defaults to registered/forecast-YYYYMMDD.json')
    args=p.parse_args()
    clock=datetime.now(SH); qs,series=load_quotes(args.prices)
    ls,lock_series=load_quotes(args.locks,True)
    if ls and lock_series[0]!=series[0]:raise ValueError('The firm lock file does not match the spot series')
    factor_path=args.factors
    if factor_path is None:
        bundled=BASE.parent/'shanghai_factors'/'factors.csv'
        if bundled.exists():factor_path=bundled
    exp=Experiment(qs,series,load_factors(factor_path),ls)
    if args.command!='replay' and args.as_of:p.error('--as-of is only for retrospective replay')
    decision=None
    if args.command=='replay':
        at=moment(args.as_of) if args.as_of else clock
        if at>clock: p.error('Cannot report a future replay cutoff')
        result=exp.replay(at)
    elif args.command=='freeze':
        if not args.decision:p.error('freeze needs --decision')
        decision=monday(args.decision)
        result=freeze(exp,decision,clock)
    else:
        if not args.record:p.error('score needs --record')
        result=score(json.loads(args.record.read_text(encoding='utf8')),exp,clock)
        result['forecast_sha256']=digest(args.record)
    result['input_sha256']={'prices':digest(args.prices),'locks':digest(args.locks),'factors':digest(factor_path) if factor_path else None,
                            'protocol':digest(BASE/'PROTOCOL.md'),'implementation':digest(Path(__file__))}
    dest=output_path(args.command,args.out,decision)
    if dest:export_new(dest,result)
    else:print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))


if __name__=='__main__':cli()
