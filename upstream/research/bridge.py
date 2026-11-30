"""Current macro-only experiment with the same archive age at every decision."""
import argparse
import datetime as dt
import json
import math
from pathlib import Path
import numpy as np
from research.run import (ROOT,EXTERNAL,available,idx,label,load,month_end,number,
                          quantile80,ridge,scores,with_bls,with_calendar)

NAMES=("macro_ridge","stale_last","stale_seasonal","long_mean")
AGE=(1,2,1)


def macro_inputs(external,origin,h,decision):
    vals=[]; meta={}
    for k,lag in zip(EXTERNAL,AGE):
        upper=origin-lag
        candidates=[t for t,r in external.items() if upper-2<=t<=upper and (number(r.get(k)) or 0)>0 and
                    (not r.get(k+"_release_date") or dt.date.fromisoformat(r[k+"_release_date"])<=decision)]
        if not candidates: return None
        t=max(candidates); v=float(external[t][k])
        earlier=number(external.get(t-3,{}).get(k))
        if not earlier or earlier<=0: return None
        vals += [math.log(v), math.log(v/earlier)]
        meta[k]={"month":label(t),"value":v}
    vals += [math.sin(2*math.pi*(origin+h)/12),math.cos(2*math.pi*(origin+h)/12)]
    return np.array(vals),meta


def experiment(market,external,date):
    now=idx(date.isoformat())
    sample={t:float(row["cost_usd_kg"]) for t,row in market.items() if
            available(row,"market",t,date) and (number(row.get("cost_usd_kg")) or 0)>0}
    first,end=min(sample),max(sample); lag=now-end
    if lag<2: raise ValueError("bridge is intended for stale observations")
    hold=end-23
    output={"as_of":date.isoformat(),"last_label_month":label(end),"archive_age_months":lag,
            "holdout_start":label(hold),"holdout_end":label(end),"metrics":[],"predictions":[],
            "forecast":[],"status":"experimental","deployable":False}
    for h in range(4):
        past=[]; library=[]; hrs=[]; current=None
        for o in range(first-3,now+1):
            decision=month_end(o).replace(day=min(date.day,month_end(o).day))
            pack=macro_inputs(external,o,h,decision)
            if pack is None: continue
            x,meta=pack; t=o+h
            cut=o-lag
            known=[z for z in sorted(sample) if z<=cut and available(market[z],"market",z,decision)]
            train=[(f,yy) for z,f,yy in library if z<=cut and available(market[z],"market",z,decision)]
            if len(train)>=24 and known and (t in sample or o==now):
                X=np.stack([f for f,_ in train]); y=np.array([v for _,v in train])
                seasonal=[z for z in known if (z-t)%12==0]
                if not seasonal: raise ValueError("missing seasonal comparison")
                ps=(ridge(X,y,x),sample[known[-1]],sample[seasonal[-1]],sum(sample[z] for z in known)/len(known))
                for name,p in zip(NAMES,ps):
                    p=max(0.,p)
                    # Only out-of-origin errors for labels visible despite the simulated embargo.
                    err=[e for z,m,e in past if m==name and z<=cut and available(market[z],"market",z,decision)]
                    width=quantile80(err)
                    row={"origin":label(o),"target":label(t),"horizon":h,"model":name,"prediction":p,
                         "latest_visible_month":label(known[-1]),"train_n":len(train),"calibration_n":min(len(err),36),
                         "lower80":max(0,p-width) if width is not None else None,"upper80":p+width if width is not None else None}
                    if o==now and name=="macro_ridge":
                        names=[k+suffix for k in EXTERNAL for suffix in ("_log_level","_3m_log_change")]
                        out=[names[j] for j in range(6) if x[j]<X[:,j].min()-1e-9 or x[j]>X[:,j].max()+1e-9]
                        current={**row,"outside_training_range":out,"macro_as_of":meta}
                    if t in sample:
                        a=sample[t]; past.append((t,name,a-p))
                        if t>=hold: hrs.append({**row,"actual":a})
            if t in sample: library.append((t,x,sample[t]))
        if current is None: raise ValueError("missing current macro inputs or train history")
        metric=[]
        for name in NAMES:
            rows=[r for r in hrs if r["model"]==name]
            if len(rows)!=24 or any(r["lower80"] is None for r in rows):
                raise ValueError(f"need 24 individually calibrated out-of-origin errors H{h}/{name}")
            m={"horizon":h,"model":name,**scores(rows)}
            m["mean_width80"]=float(np.mean([r["upper80"]-r["lower80"] for r in rows]))
            m["min_calibration_n"]=min(r["calibration_n"] for r in rows)
            metric.append(m)
        proposed=metric[0]
        reasons=[]
        if proposed["mae"]>=min(m["mae"] for m in metric[1:]): reasons.append("MAE 未优于全部同信息基线")
        if proposed["coverage80"]<.75: reasons.append("名义 80% 区间实际覆盖低于 75%")
        if current["outside_training_range"]: reasons.append("当前宏观因子超出训练样本范围")
        current["diagnostics"]=reasons
        output["forecast"].append(current); output["predictions"]+=hrs; output["metrics"]+=metric
    return output


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--as-of",type=dt.date.fromisoformat,required=True)
    p.add_argument("--market",type=Path,default=ROOT/"data/market.csv")
    p.add_argument("--out",type=Path,default=ROOT/"research/bridge.json")
    args=p.parse_args()
    market=with_calendar(load(args.market),load(ROOT/"data/trade_calendar.csv",True))
    result=experiment(market,with_bls(load(ROOT/"data/external.csv"),load(ROOT/"data/bls_releases.csv",True)),args.as_of)
    args.out.write_text(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=1)+"\n",encoding="utf-8")
    f=result["forecast"][0]
    lines=["# 当前决策日：宏观信息与档案缺口实验","",
           f"决策日 {result['as_of']}。中国统计目标止于 {result['last_label_month']}，相隔 {result['archive_age_months']} 个月。以下独立检验仅以已观察到的燃油、亚洲入境指数、汇率和日历月份建模，不使用近期中国成本或 HS2 数据。主研究仍以其单独列出的历史起算日为准。","",
           "|当前公开因子|月份|值|","|---|---|---:|"]
    for k,v in f["macro_as_of"].items(): lines.append(f"|{k}|{v['month']}|{v['value']:.4f}|")
    lines+=["","每个历史起点都屏蔽与当前相同月数的中国标签，最近值、同月季节值和长期均值也只使用屏蔽前可见数据。宏观量假定航油与汇率上月、亚洲指数两个月前可见（最多再滞后两个月），使用对数水平及三个月变化。岭回归惩罚固定为 8，训练至少 24 组；校准仅取模型当时真正发出的预测，在其真实值通过同一禁运条件后才进入残差池。最后连续 24 个月逐月评估，区间基于最近最多 36 个历史绝对误差。历史发布值按当前修订版重建。","",
            "|期|宏观 MAE|最近值 MAE|季节 MAE|长期均值 MAE|覆盖|平均宽度|最少校准数|","|---|---:|---:|---:|---:|---:|---:|---:|"]
    for h in range(4):
        m=[x for x in result["metrics"] if x["horizon"]==h]; lines.append(f"|H{h}|"+"|".join(f"{x['mae']:.3f}" for x in m)+f"|{m[0]['coverage80']:.1%}|{m[0]['mean_width80']:.3f}|{m[0]['min_calibration_n']}|")
    lines+=["","|目标月|中心估算 USD/kg|80% 实验区间|诊断|","|---|---:|---|---|"]
    for r in result["forecast"]:
        flags="；".join(r["diagnostics"]) or "通过本次阈值，仍属有限样本实验"
        lines.append(f"|{r['target']}|{r['prediction']:.3f}|{r['lower80']:.3f}–{r['upper80']:.3f}|{flags}|")
    lines+=["","诊断阈值在评估前固定：中心估算的 MAE 至少优于三个同信息基线；名义 80% 区间的实测覆盖须达到 75%；任何宏观对数水平或三个月变化超出该模型训练样本的最小–最大范围都会标注。这一范围检查针对单个变量。",
            "","采购决策应补充当期中国货类结构及真实询价。这里的桥接估算仅用于研究和观察当前宏观背景；样本外未胜基线、覆盖不足或因子超界的期数不能作为锁价、报价或年度预算依据。","",
            f"复现：`python -m research.bridge --as-of {result['as_of']}`。"]
    args.out.with_name("CURRENT.md").write_text("\n".join(lines)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
