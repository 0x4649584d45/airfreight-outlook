"""Monthly direct forecasts of the reported charges/weight indicator. Run as python -m research.run from the project root."""
import argparse
import calendar
import csv
import datetime as dt
import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
MODELS = ("last", "seasonal", "smooth", "ridge", "ridge_external", "boost")
EXTERNAL=("jet_usd_gal","asia_inbound_index","cny_per_usd")
SINGLES=("ridge_jet","ridge_asia","ridge_fx")
LAGS = {"market": 2, "jet_usd_gal": 1, "asia_inbound_index": 2, "cny_per_usd":1}


def idx(s):
    year, month = map(int, s[:7].split("-"))
    if not 1 <= month <= 12:
        raise ValueError(f"invalid month: {s}")
    return year * 12 + month - 1


def label(i):
    return f"{i // 12:04}-{i % 12 + 1:02}"


def month_end(i):
    y, m = i // 12, i % 12 + 1
    return dt.date(y, m, calendar.monthrange(y, m)[1])


def number(x):
    try:
        value = float(x)
        return value if math.isfinite(value) else None
    except (TypeError, ValueError):
        return None


def load(path, optional=False):
    if optional and not path.exists():
        return {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        result = {}
        for row in csv.DictReader(f):
            i = idx(row["month"])
            if i in result:
                raise ValueError(f"duplicate month in {path}: {row['month']}")
            result[i] = row
        return result


def with_calendar(market,calendar_rows):
    joined={}
    for i,row in market.items():
        r=dict(row)
        if i in calendar_rows:
            release=calendar_rows[i]["release_date"]
            parsed=dt.date.fromisoformat(release)
            if parsed<=month_end(i): raise ValueError("release date precedes reference month end")
            r["release_date"]=release
        joined[i]=r
    return joined


def check_units(market):
    for i,r in market.items():
        c,w,p=(number(r.get(k)) for k in ("air_charges_usd","air_weight_kg","cost_usd_kg"))
        if c is None or w is None or p is None or w<=0 or c<0 or not math.isclose(c/w,p,rel_tol=1e-7,abs_tol=1e-8):
            raise ValueError(f"{label(i)}: charges/positive weight must match USD/kg")


def with_bls(external,bls):
    joined={i:dict(v) for i,v in external.items()}
    for i,row in bls.items():
        if number(row.get("asia_inbound_index")) is None: continue
        dest=joined.setdefault(i,{})
        dest.update(asia_inbound_index=row["asia_inbound_index"],
                    asia_inbound_index_release_date=row["release_date"])
    return joined


def capacity_inputs(capacity,o,date):
    keys=("freighter_payload_kg","offered_seats","freighter_departures")
    eligible=[i for i in capacity if month_end(i+5)<=date and o-i<=7]
    if not eligible: return [np.nan]*4
    last=max(eligible)
    r=capacity[last]; y=capacity.get(last-12,{})
    values=[]
    for key in keys:
        value=number(r.get(key)); prior=number(y.get(key))
        if key=="freighter_payload_kg":
            values.append(math.log1p(value) if value is not None and value>=0 else np.nan)
        values.append(math.log1p(value)-math.log1p(prior) if value is not None and prior is not None and min(value,prior)>=0 else np.nan)
    return values


def lunar_inputs(dates,target):
    end=month_end(target); start=end.replace(day=1)
    holiday=dates.get(end.year)
    if holiday is None: return [np.nan,np.nan]
    def overlap(a,b): return max(0,(min(b,end)-max(a,start)).days+1)/end.day
    return [overlap(holiday-dt.timedelta(days=14),holiday-dt.timedelta(days=1)),
            overlap(holiday,holiday+dt.timedelta(days=6))]


def lunar_calendar(path):
    if not path.is_file(): return {}
    with path.open(encoding="utf-8-sig",newline="") as f:
        dates=[dt.date.fromisoformat(r["new_year_date"]) for r in csv.DictReader(f)]
    if len({d.year for d in dates})!=len(dates): raise ValueError("duplicate lunar calendar year")
    return {d.year:d for d in dates}


def available(row, key, i, date):
    raw = row.get(f"{key}_release_date") or row.get("release_date")
    return (dt.date.fromisoformat(raw[:10]) if raw else month_end(i + LAGS[key])) <= date


def features(market, external, origin, h, date=None):
    date = date or month_end(origin)
    known = {i: number(r["cost_usd_kg"]) for i, r in market.items()
             if i <= origin and available(r, "market", i, date) and number(r["cost_usd_kg"]) is not None}
    if not known:
        return None
    last = max(known)
    if any(last - k not in known for k in range(12)):
        return None
    history = np.array([known[last-k] for k in range(12)])
    target = origin + h
    sea = known.get(target-12)
    if sea is None:
        return None
    # Price scale is learned exclusively from the model's available training rows.
    core = [*history[:3], history[:3].mean(), history[:6].mean(), history.mean(),
            history[0]-history[2], sea, math.sin(2*math.pi*target/12),
            math.cos(2*math.pi*target/12), origin-last]
    wt = number(market[last].get("air_weight_kg"))
    prev = number(market[last-1].get("air_weight_kg"))
    core += [math.log(wt / prev) if wt and prev and wt > 0 and prev > 0 else np.nan]
    ext = []
    for key in EXTERNAL:
        obs = sorted((i, number(r.get(key))) for i,r in external.items()
                     if i <= origin and number(r.get(key)) is not None and available(r,key,i,date))
        # Do not carry arbitrarily stale external observations forward.
        values = dict(obs)
        if obs and origin-obs[-1][0] <= 4:
            i, v = obs[-1]
            ext += [v, v-values.get(i-1,np.nan)]
        else:
            ext += [np.nan,np.nan]
    return np.array(core), np.array(core+ext), float(history[0]), sea, float(np.average(history,weights=0.70**np.arange(12)))


def preprocess(X, x):
    # Constant and missing features carry no artificial variance.
    n = np.isfinite(X).sum(axis=0)
    mean = np.nansum(X,axis=0)/np.maximum(n,1)
    xc = np.where(np.isfinite(X),X-mean,0)
    scale = np.sqrt(np.sum(xc**2,axis=0)/np.maximum(n,1))
    scale[scale < 1e-9] = 1
    return xc/scale, np.where(np.isfinite(x),x-mean,0)/scale


def ridge(X,y,x):
    X,x = preprocess(X,x)
    coef = np.linalg.solve(X.T@X + 8*np.eye(X.shape[1]), X.T@(y-y.mean()))
    return float(y.mean()+x@coef)


def boost(X,y,x):
    """Squared-error gradient boosting with quantile stumps; fixed ex ante parameters."""
    X,x = preprocess(X,x)
    j,t = [],[]
    for col in range(X.shape[1]):
        for threshold in np.unique(np.quantile(X[:,col],[.2,.4,.6,.8])):
            j.append(col); t.append(threshold)
    mask = X[:,j] <= t
    a,b = mask.sum(axis=0), (~mask).sum(axis=0)
    valid = (a>=4)&(b>=4)
    if not valid.any():
        return float(y.mean())
    mask = mask[:,valid].astype(float)
    newmask = (x[j]<=t)[valid]
    a,b = a[valid],b[valid]
    residual = y-y.mean()
    pred = y.mean()
    for _ in range(28):
        leftsum = residual @ mask
        left, right = leftsum/a, (residual.sum()-leftsum)/b
        k = np.argmax(a*left**2+b*right**2)
        pred += .12*(left[k] if newmask[k] else right[k])
        residual = residual-.12*np.where(mask[:,k],left[k],right[k])
    return float(pred)


def scores(rows):
    p=np.array([r["prediction"] for r in rows]); y=np.array([r["actual"] for r in rows])
    lo=np.array([r["lower80"] if r["lower80"] is not None else np.nan for r in rows])
    hi=np.array([r["upper80"] if r["upper80"] is not None else np.nan for r in rows])
    ok=np.isfinite(lo)
    return {"n":len(rows),"mae":float(np.mean(abs(p-y))),"rmse":float(np.mean((p-y)**2)**.5),
            "mape":float(100*np.mean(abs(p-y)/y)), "bias":float(np.mean(p-y)),
            "interval_n":int(ok.sum()),"coverage80":float(np.mean((lo[ok]<=y[ok])&(hi[ok]>=y[ok]))) if ok.any() else None}


def quantile80(errors):
    if len(errors)<8:
        return None
    s=sorted(abs(e) for e in errors[-36:])
    return s[min(len(s)-1,math.ceil(.8*(len(s)+1))-1)]


def run(market, external, asof, mix=None, capacity=None, holidays=None):
    if not market:
        raise ValueError("no market history available")
    market = {i:r for i,r in market.items() if available(r,"market",i,asof) and
              number(r.get("cost_usd_kg")) is not None and number(r["cost_usd_kg"])>0}
    if len(market)<84:
        raise ValueError(f"need >=84 positive monthly observations for distinct training, selection and 24-month evaluation; got {len(market)}")
    first,end=min(market),max(market)
    requested_date=asof
    if idx(asof.isoformat())-end>4:
        asof=month_end(end+2)
    hold=end-23
    release_guard=month_end(hold-4)  # earlier than the earliest holdout origin (H3)
    today=idx(asof.isoformat())
    active=[j for j,k in enumerate(EXTERNAL) if any(i<=today and number(row.get(k)) is not None for i,row in external.items())]
    models=[m for m in MODELS if m!="ridge_external" or active]+[SINGLES[j] for j in active]
    if mix:
        models+=["ridge_mix","boost_mix"]
    if capacity: models+=["ridge_capacity"]
    if holidays: models+=["ridge_calendar"]
    result={"target_label":"China → U.S. / Census air import charges per kg","unit":"USD/kg",
            "as_of":asof.isoformat(),"requested_as_of":requested_date.isoformat(),
            "forecast_context":"archival" if asof!=requested_date else "current",
            "market_release_date_count":sum(bool(r.get("market_release_date") or r.get("release_date")) for r in market.values()),
            "holdout_start":label(hold),"holdout_end":label(end),
            "observations":[{"month":label(i),"cost_usd_kg":float(market[i]["cost_usd_kg"])} for i in sorted(market)],
            "metrics":[],"predictions":[],"forecast":[],"previous_forecast":[],"selected_models":{},"selection":[],
            "assumed_month_end_release_lags":LAGS,"ablations":[]}
    for h in range(4):
        history=[]; past=[]; allpred=[]
        # Each training snapshot is itself constructed using only features available at its origin.
        for o in list(range(first,today))+[today]:
            d=asof if o==today else month_end(o)
            f=features(market,external,o,h,d)
            if f is None:
                continue
            if mix:
                panel_features=mix.get(o-int(f[0][10]),[np.nan]*6)
                f=(*f,np.r_[f[0],panel_features])
            if capacity:
                f=(*f,np.r_[f[0],capacity_inputs(capacity,o,d)])
            if holidays:
                f=(*f,np.r_[f[0],lunar_inputs(holidays,o+h)])
            target=o+h
            train=[(z,yy) for ti,z,yy in history if available(market[ti],"market",ti,d)]
            if len(train)>=24 and (target in market or o>=today-1):
                core=np.stack([z[0] for z,_ in train]); y=np.array([yy for _,yy in train])
                p={"last":f[2],"seasonal":f[3],"smooth":f[4],"ridge":ridge(core,y,f[0]),"boost":boost(core,y,f[0])}
                if mix:
                    panel=np.stack([z[5] for z,_ in train])
                    p.update(ridge_mix=ridge(panel,y,f[5]),boost_mix=boost(panel,y,f[5]))
                if capacity:
                    ci=5+bool(mix)
                    cap=np.stack([z[ci] for z,_ in train])
                    p["ridge_capacity"]=ridge(cap,y,f[ci])
                if holidays:
                    cal=np.stack([z[-1] for z,_ in train])
                    p["ridge_calendar"]=ridge(cal,y,f[-1])
                if "ridge_external" in models:
                    ext=np.stack([z[1] for z,_ in train])
                    p["ridge_external"]=ridge(ext,y,f[1])
                    for j in active:
                        inds=[*range(len(f[0])),len(f[0])+2*j,len(f[0])+2*j+1]
                        p[SINGLES[j]]=ridge(ext[:,inds],y,f[1][inds])
                for name,v in p.items():
                    v=max(0.,v)
                    errors=[e for ti,m,e in past if m==name and available(market[ti],"market",ti,d)]
                    width=quantile80(errors)
                    row={"origin":label(o),"target":label(target),"horizon":h,"model":name,"prediction":v,
                         "origin_as_of":d.isoformat(),"latest_visible_month":label(o-int(f[0][10])),
                         "lower80":max(0,v-width) if width is not None else None,"upper80":v+width if width is not None else None}
                    if o==today:
                        result["forecast"].append(row)
                    if o==today-1:
                        result["previous_forecast"].append(row)
                    if target in market:
                        a=float(market[target]["cost_usd_kg"])
                        row={**row,"actual":a}
                        allpred.append(row); past.append((target,name,a-v))
            if target in market:
                history.append((target,f,float(market[target]["cost_usd_kg"])))
        valid=[r for r in allpred if idx(r["target"])<hold and available(market[idx(r["target"])],"market",idx(r["target"]),release_guard)]
        # Compare the same last 24 validation months and choose before examining the holdout.
        board=[]
        for name in models:
            vr=[r for r in valid if r["model"]==name][-24:]
            if not vr:
                continue
            board.append({"horizon":h,"model":name,"start":vr[0]["target"],"end":vr[-1]["target"],**scores(vr)})
        if not board:
            raise ValueError("insufficient pre-holdout validation months")
        selected=min(board,key=lambda v:v["mae"])["model"]
        result["selected_models"][str(h)]=selected
        result["selection"].extend(board)
        hr=[r for r in allpred if idx(r["target"])>=hold]
        result["predictions"].extend(hr)
        for name in models:
            rr=[r for r in hr if r["model"]==name]
            if len(rr)!=24:
                raise ValueError(f"holdout lacks complete calendar coverage: H{h}, {name} has {len(rr)}/24")
            result["metrics"].append({"horizon":h,"model":name,**scores(rr)})
    result["forecast"]=[r for r in result["forecast"] if r["model"]==result["selected_models"][str(r["horizon"])]]
    result["previous_forecast"]=[r for r in result["previous_forecast"] if r["model"]==result["selected_models"][str(r["horizon"])]]
    if len(result["forecast"])!=4:
        raise ValueError("insufficient recent features for current forecast")
    for h in range(4):
        group={r["model"]:r for r in result["metrics"] if r["horizon"]==h}
        for key in ["ridge_external",*SINGLES]:
            if key in group:
                result["ablations"].append({"horizon":h,"base":"ridge","added":key,
                    "mae_change":group[key]["mae"]-group["ridge"]["mae"]})
        if mix:
            for base,added in (("ridge","ridge_mix"),("boost","boost_mix")):
                result["ablations"].append({"horizon":h,"base":base,"added":added,
                    "mae_change":group[added]["mae"]-group[base]["mae"]})
        if capacity:
            result["ablations"].append({"horizon":h,"base":"ridge","added":"ridge_capacity",
                "mae_change":group["ridge_capacity"]["mae"]-group["ridge"]["mae"]})
        if holidays:
            result["ablations"].append({"horizon":h,"base":"ridge","added":"ridge_calendar",
                "mae_change":group["ridge_calendar"]["mae"]-group["ridge"]["mae"]})
    if capacity:
        dates=sorted(capacity)
        result["capacity"]={"start":label(dates[0]),"end":label(dates[-1]),"months":len(dates),
                            "missing_months":[label(i) for i in range(dates[0],dates[-1]+1) if i not in capacity],
                            "release_lag_months":5,
                            "holdout_complete_feature_rows":sum(np.isfinite(capacity_inputs(capacity,o,month_end(o))).all() for o in range(hold-3,end+1)).item(),
                            "holdout_distinct_origins":end-hold+4}
    return result
def comparison(market,external,asof):
    price={i:number(r.get("cost_usd_kg")) for i,r in market.items() if available(r,"market",i,asof)}
    asia={i:number(r.get("asia_inbound_index")) for i,r in external.items() if available(r,"asia_inbound_index",i,asof)}
    pairs=[]
    for i in sorted(price.keys()&asia.keys()):
        values=(price[i],price.get(i-1),asia[i],asia.get(i-1))
        if all(v is not None and v>0 for v in values):
            pairs.append((i,100*math.log(values[0]/values[1]),100*math.log(values[2]/values[3])))
    if len(pairs)<3:
        return {"status":"insufficient","n":len(pairs)}
    a,b=(np.array([r[j] for r in pairs]) for j in (1,2))
    def ranks(v):
        return np.array([np.sum(v<x)+(np.sum(v==x)+1)/2 for x in v])
    def corr(x,y):
        return float(np.corrcoef(x,y)[0,1]) if np.std(x)>0 and np.std(y)>0 else None
    divergences=sorted((p for p in pairs if p[1]*p[2]<0),key=lambda v:abs(v[1]-v[2]),reverse=True)
    return {"status":"computed","n":len(pairs),"start":label(pairs[0][0]),"end":label(pairs[-1][0]),
            "pearson":corr(a,b),"spearman":corr(ranks(a),ranks(b)),
            "divergences":[{"month":label(i),"china_log_change_x100":v,"asia_log_change_x100":w} for i,v,w in divergences[:3]]}


def strategies(result, market, premium=.03):
    selected=result["selected_models"]["1"]
    rows=[r for r in result["predictions"] if r["horizon"]==1 and r["model"]==selected]
    records={x:[] for x in ("spot","lock_50","forecast_rule")}
    for r in rows:
        o=idx(r["origin"])
        last=max(i for i,v in market.items() if i<=o and available(v,"market",i,month_end(o))
                 and (number(v.get("cost_usd_kg")) or 0)>0)
        quote=(1+premium)*float(market[last]["cost_usd_kg"])
        for name,share in (("spot",0),("lock_50",.5),("forecast_rule",.75 if r["prediction"]>quote else .25)):
            records[name].append((share*quote+(1-share)*r["actual"],share,r["target"]))
    out=[]
    for name,data in records.items():
        costs=np.array([r[0] for r in data]); tail=math.ceil(.10*len(data))
        out.append({"name":name,"n":len(data),"mean_cost_usd_kg":float(costs.mean()),
                    "p95_cost_usd_kg":float(np.quantile(costs,.95)),
                    "cvar90_usd_kg":float(np.mean(sorted(costs)[-tail:])),
                    "worst_cost_usd_kg":float(costs.max()),"worst_month":data[costs.argmax()][2],
                    "mean_lock_share":float(np.mean([r[1] for r in data]))})
    return out


def report(r, path):
    lines=["# 中国发美国航空进口单位费用：滚动预测实验",
           "",f"快照 {r['as_of']}；目标样本 {r['observations'][0]['month']} 至 {r['observations'][-1]['month']}；封存检验 {r['holdout_start']} 至 {r['holdout_end']}。",
           "","指标是申报航空进口费用合计除以实际重量合计（USD/kg）。它随货物组合、保险及其他进口运输费用变化；采购场景仅演示该指标的波动如何影响成本。",
           "","## 实验设计","",
           "每个历史预测在月末发出。H0 估算当月尚未公布的指标；H1/H2/H3 分别预测随后一至三个月。月度数据若有实际 release_date 则采用该日，否则 Census 假定观察月之后第二个月月底、EIA 与 ECB 次月底、BLS 第二个月月底可见。各模型使用当前抓取的历史修订值模拟当时的信息范围，属于伪实时回测。当前预测使用列明的实际截止日。",
           "","以最近已公布值、去年同月值、12 月指数加权均值（衰减 0.70）作为基准；进一步比较岭回归（训练期标准化，惩罚 8）、加外部变量的岭回归以及 28 轮树桩梯度提升（学习率 0.12）。直接按各预测期建模，扩展训练窗至少 24 个已公布标签。历史价格、季节正余弦、货重环比与观察滞后可见；外部价格水平和月变化按各自发布日期取得，缺失特征以训练期均值替代。",
           "","在最早封存预测出具之前，按此前最近至多 24 个已公布验证月的 MAE 各选一个模型。最后 24 个目标月用于独立检验；模拟逐月收到新数据后重新拟合，模型类型与参数保持固定。80%区间用最近最多 36 个同模型、同预测期、已公布历史绝对误差的有限样本分位数；风险结构变化时实际覆盖可偏离 80%。",
           "","## 封存表现","",
           "|期|预选模型|MAE|RMSE|MAPE|80%覆盖|平均宽度|最差绝对误差（月）|","|---|---|---:|---:|---:|---:|---:|---|"]
    s=r["selection"][0]
    ix=lines.index("## 封存表现")
    lines[ix:ix]=[f"本次运行的预选验证目标月为 {s['start']} 至 {s['end']}（{s['n']} 个月）。{len(r['observations'])} 个市场月份中 {r['market_release_date_count']} 个月采用已核对的实际发布日，其他月份采用上述保守假设。MAE、RMSE、宽度与绝对误差均以 USD/kg 计。",""]
    by={(z["horizon"],z["model"]):z for z in r["metrics"]}
    improvements=[h for h in range(4) if by[h,r["selected_models"][str(h)]]["mae"]<by[h,"last"]["mae"]]
    imp_text="、".join("H"+str(h) for h in improvements) or "无"
    strat={z["name"]:z for z in r["strategy"]}
    delta=strat["forecast_rule"]["mean_cost_usd_kg"]-strat["spot"]["mean_cost_usd_kg"]
    tail=strat["forecast_rule"]["cvar90_usd_kg"]-strat["spot"]["cvar90_usd_kg"]
    lead=[f"预选模型在 {len(improvements)}/4 个期限上比最近已公布值具有更低的封存 MAE（{imp_text}）。在假定锁价比已公布成本高 3% 的 H1 情景中，预测规则相对全现货的平均成本差为 {delta:+.3f} USD/kg，最贵三个月平均成本差为 {tail:+.3f} USD/kg。"]
    if any(x["added"]=="boost_mix" for x in r["ablations"]):
        lead+=[f"加入货类面板后，提升树的 MAE 在 {sum(x['added']=='boost_mix' and x['mae_change']<0 for x in r['ablations'])}/4 个期限降低，岭回归在 {sum(x['added']=='ridge_mix' and x['mae_change']<0 for x in r['ablations'])}/4 个期限降低。"]
    lines[4:4]=["","## 这组数据支持什么","",*lead,""]
    for row in r["metrics"]:
        h=row["horizon"]
        if row["model"]!=r["selected_models"][str(h)]: continue
        lines.append(f"|H{h}|{row['model']}|{row['mae']:.3f}|{row['rmse']:.3f}|{row['mape']:.1f}%|{row['coverage80']:.0%}|{row['mean_width80']:.3f}|{row['worst_abs_error']:.3f}（{row['worst_month']}）|")
    for h in range(4):
        base=next(v for v in r["metrics"] if v["horizon"]==h and v["model"]=="last")
        chosen=next(v for v in r["metrics"] if v["horizon"]==h and v["model"]==r["selected_models"][str(h)])
        diff=chosen["mae"]-base["mae"]
        lines+=["",f"H{h} 的预选方法相对最近已公布值的 MAE 差为 {diff:+.3f} USD/kg；24 个封存月有 {round(chosen['coverage80']*chosen['interval_n'])} 个月落入名义 80% 区间。"]
    lines+=["","负差表示改善。只有 24 个连续目标月，各预测期与相邻月份的误差相互关联，不能把这些数值差异当作独立重复实验得到的显著优势。"]
    lines += ["","## 基准及特征消融","","负 MAE 差表示加入外部数据后误差较低；比较使用相同目标月与岭回归参数。差值反映预测表现，不能直接解释为燃油的因果作用。","",
              "|期|最近值|季节|平滑|岭回归|岭回归＋外部|提升树桩|加入外部变量 MAE 差|","|---|---:|---:|---:|---:|---:|---:|---:|"]
    for h in range(4):
        d={v["model"]:v["mae"] for v in r["metrics"] if v["horizon"]==h}
        vals=[f"{d[k]:.3f}" if k in d else "—" for k in MODELS]
        delta=f"{d['ridge_external']-d['ridge']:+.3f}" if "ridge_external" in d else "—"
        lines.append(f"|H{h}|"+ "|".join(vals+[delta])+"|")
    lines+=["","各单一外部因子相对于相同核心岭回归的 MAE 差（USD/kg）：",
            "","|期|航油|亚洲入境指数|人民币/美元|","|---|---:|---:|---:|"]
    for h in range(4):
        ds={x["added"]:x["mae_change"] for x in r["ablations"] if x["horizon"]==h}
        lines.append(f"|H{h}|"+"|".join(f"{ds[k]:+.3f}" if k in ds else "—" for k in SINGLES)+"|")
    if any(a["added"]=="boost_mix" for a in r["ablations"]):
        lines+=["","面板增强模型在预测时使用最新已公布 HS2 月份的重量集中度（各章重量份额平方和）、最大章份额、机械/电气（84、85 章）及针织/非针织服装（61、62 章）份额、各章单位费用的货重加权标准差，以及当期实际组合成本减去前 12 月参照权重成本。两组模型参数与全国版相同；下表列出相对各自全国版的 MAE 差。",
                "","|期|面板岭回归－全国岭回归|面板提升树－全国提升树|","|---|---:|---:|"]
        for h in range(4):
            ds={x["added"]:x["mae_change"] for x in r["ablations"] if x["horizon"]==h}
            lines.append(f"|H{h}|{ds['ridge_mix']:+.3f}|{ds['boost_mix']:+.3f}|")
    if "capacity" in r:
        c=r["capacity"]
        lines+=["",f"T-100 直飞航段供给另作单因子组检验：数据 {c['start']} 至 {c['end']} 共 {c['months']} 月，源文件间缺 {len(c['missing_months'])} 月。固定至少滞后 5 个月，最多使用 7 个月前的较旧观测。特征是全货机可用载荷 log(1+x) 水平及同比、客运供给座位及全货机架次的 log(1+x) 同比；{c['holdout_distinct_origins']} 个封存决策月有 {c['holdout_complete_feature_rows']} 个具备全部四项特征。航段的出发地与海关货物原产地是不同口径，无法识别经第三地转运的货量。"]
        for a in r["ablations"]:
            if a["added"]=="ridge_capacity":
                lines.append(f"- H{a['horizon']}：加入供给变量相对全国岭回归的 MAE 差 {a['mae_change']:+.3f} USD/kg。")
    if any(a["added"]=="ridge_calendar" for a in r["ablations"]):
        lines+=["","春节日历检验只增加两项可预知变量：目标月落入正月初一前 14 天备货窗口的天数占比，以及落入初一至初七窗口的天数占比。窗口是统一假设，不能代替企业实际停工安排。"]
        for a in r["ablations"]:
            if a["added"]=="ridge_calendar":
                lines.append(f"- H{a['horizon']}：加入春节变量的 MAE 差 {a['mae_change']:+.3f} USD/kg。")
    cmp=r["asia_comparison"]
    if cmp["status"]=="computed":
        fmt=lambda v: f"{v:.3f}" if v is not None else "无定义"
        lines+=["",f"亚洲入境空运价格指数与中国货物单位费用的当月对数变化在 {cmp['start']} 至 {cmp['end']} 共有 {cmp['n']} 组成对观测；Pearson {fmt(cmp['pearson'])}，Spearman {fmt(cmp['spearman'])}。这是同月描述性比较：地区覆盖、价格调查、货物组成及计量单位不同。"]
        for v in cmp["divergences"]:
            lines.append(f"- {v['month']}：中国单位费用对数变化 ×100 为 {v['china_log_change_x100']:+.2f}，亚洲指数为 {v['asia_log_change_x100']:+.2f}。")
    if r["forecast_context"]=="archival":
        lines+=["",f"**历史时点预测**：提取时点 {r['requested_as_of']} 与目标样本末月相隔超过四个月，因此以最后样本月之后第二个月月底 {r['as_of']} 重放预测。"]
    lines+=["","## 预测与区间","","|起算月|目标月|期|模型|预测 USD/kg|80% 区间|","|---|---|---|---|---:|---|"]
    for row in r["forecast"]:
        lines.append(f"|{row['origin']}|{row['target']}|H{row['horizon']}|{row['model']}|{row['prediction']:.3f}|{row['lower80']:.3f}–{row['upper80']:.3f}|")
    lines+=["","## 采购规则：同一封存期的假设场景","",
            "每月等量采购；H1 决策时，将最近已公布单位费用乘以 1.03 作为假设锁价，余量以目标月实际指标结算。比较全现货、固定锁定 50%、预测高于假设锁价时锁 75% 否则锁 25%。忽略最低承诺量、容量约束、税费与滑点。这里的锁价是统一的情景假设，实际谈判报价和成交结果需另行采集。CVaR90 取最贵的 3 个封存月份均值。",
            "","|规则|平均 USD/kg|P95|CVaR90|最贵月费用|平均锁定比例|","|---|---:|---:|---:|---:|---:|"]
    for s in r["strategy"]:
        lines.append(f"|{s['name']}|{s['mean_cost_usd_kg']:.3f}|{s['p95_cost_usd_kg']:.3f}|{s['cvar90_usd_kg']:.3f}|{s['worst_cost_usd_kg']:.3f}|{s['mean_lock_share']:.0%}|")
    for scenario in r["premium_sensitivity"]:
        st={row["name"]:row for row in scenario["strategies"]}
        lines+=["",f"假设溢价 {scenario['premium']:.0%}：预测规则相对全现货的平均成本差 {st['forecast_rule']['mean_cost_usd_kg']-st['spot']['mean_cost_usd_kg']:+.3f} USD/kg，最贵三个月均值差 {st['forecast_rule']['cvar90_usd_kg']-st['spot']['cvar90_usd_kg']:+.3f} USD/kg。"]
    comp=r["composition"]
    lines+=["","## 货物组合检验",""]
    if comp["status"]=="computed":
        lines.append(f"以封存前固定 12 个月的品类货重汇总确定固定权重，基期每月有正重量才可纳入；按基期重量从高到低选择，目标覆盖至少 95% 基期重量，实际覆盖 {comp['base_weight_coverage']:.1%}。封存期观测齐全的 {comp['n_months']} 个月中，{comp['n_categories']} 个可比品类按当月货重计算的指标与固定权重指标的平均绝对差为 {comp['mean_abs_mix_gap']:.3f} USD/kg。月度覆盖和两种指标见 JSON。HS2 内部更细品类、线路与服务组合仍可能变化。")
    else:
        lines.append(comp.get("reason","基期或评价期缺少可比较的完整面板。")+" 因此总费用/总重量的变化同时包含品类组合与单位费用变化。")
    lines+=["","## 复现","","从项目根目录运行 `python -m research.run --as-of "+r["requested_as_of"]+"`（需 NumPy）。逐月预测、所有模型指标、验证期和假设参数保存在 `research/results.json`。"]
    path.write_text("\n".join(lines)+"\n",encoding="utf-8")


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--as-of",type=dt.date.fromisoformat,default=dt.date.today())
    p.add_argument("--market",type=Path,default=ROOT/"data/market.csv")
    p.add_argument("--external",type=Path,default=ROOT/"data/external.csv")
    p.add_argument("--calendar",type=Path,default=ROOT/"data/trade_calendar.csv")
    p.add_argument("--bls",type=Path,default=ROOT/"data/bls_releases.csv")
    p.add_argument("--capacity",type=Path,default=ROOT/"data/capacity.csv")
    p.add_argument("--lunar",type=Path,default=ROOT/"data/lunar_new_year.csv")
    p.add_argument("--hs2",type=Path,default=ROOT/"data/hs2.csv")
    p.add_argument("--out",type=Path,default=ROOT/"research/results.json")
    args=p.parse_args()
    m=with_calendar(load(args.market),load(args.calendar,True)); e=with_bls(load(args.external,True),load(args.bls,True))
    check_units(m)
    from research.composition import study, monthly_signals
    r=run(m,e,args.as_of,monthly_signals(args.hs2),load(args.capacity,True),lunar_calendar(args.lunar))
    for row in r["metrics"]:
        rows=[x for x in r["predictions"] if x["model"]==row["model"] and x["horizon"]==row["horizon"]]
        worst=max(rows,key=lambda x:abs(x["prediction"]-x["actual"]))
        row.update(mean_width80=float(np.mean([x["upper80"]-x["lower80"] for x in rows if x["upper80"] is not None])),
                   worst_month=worst["target"],worst_abs_error=abs(worst["actual"]-worst["prediction"]))
    r["strategy"]=strategies(r,m)
    r["premium_sensitivity"]=[{"premium":p,"strategies":strategies(r,m,p)} for p in (0,.06)]
    r["asia_comparison"]=comparison(m,e,dt.date.fromisoformat(r["as_of"]))
    r["composition"]=study(args.hs2,r["holdout_start"],r["holdout_end"])
    args.out.write_text(json.dumps(r,ensure_ascii=False,allow_nan=False,indent=1)+"\n",encoding="utf-8")
    report(r,args.out.with_name("REPORT.md"))


if __name__=="__main__":
    main()
