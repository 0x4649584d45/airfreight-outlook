"""Paired uncertainty of the held-out MAE difference. Does not select or refit models."""
import json
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
def intervals(diff,block,seed):
    diff=np.asarray(diff);n=len(diff);rng=np.random.default_rng(seed)
    starts=rng.integers(0,n,size=(10000,(n+block-1)//block))
    ix=((starts[:,:,None]+np.arange(block))%n).reshape(len(starts),-1)[:,:n]
    lo,hi=np.quantile(np.mean(diff[ix],axis=1),[.025,.975])
    return [float(lo),float(hi)]
def main():
    r=json.loads((ROOT/'research/results.json').read_text(encoding='utf8'));summary=[]
    for h in range(4):
        name=r['selected_models'][str(h)]
        a={v['target']:abs(v['prediction']-v['actual']) for v in r['predictions'] if v['horizon']==h and v['model']==name}
        b={v['target']:abs(v['prediction']-v['actual']) for v in r['predictions'] if v['horizon']==h and v['model']=='last'}
        if len(a)!=24 or a.keys()!=b.keys():raise ValueError('A common 24 month holdout is required')
        delta=[a[t]-b[t] for t in sorted(a)]
        summary.append({'horizon':h,'selected':name,'delta_mae':float(np.mean(delta)),'ci95_b3':intervals(delta,3,906+h),'ci95_b6':intervals(delta,6,906+h),'months_better':sum(x<0 for x in delta)})
    (ROOT/'research/paired.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
    p=ROOT/'research/UNCERTAINTY.md'
    lines=['# 少量封存月份下，领先幅度有多稳定？','','每个预测期限将同一个目标月份的绝对误差配对。下表是“预先选定模型 MAE − 最近已知值基线 MAE”，单位美元/毛重公斤；负数表示模型误差较小。为保留相邻月份的相关性，按 3 个月连续块进行循环自助抽样（10,000 次），并报告 6 个月块长的敏感性。','',
      '|期限|入选模型|MAE 差|3月块 95% 区间|6月块 95% 区间|较准月份/24|','|---|---|---:|---|---|---:|']
    for v in summary:
        fmt=lambda a:'['+', '.join(f'{x:+.3f}' for x in a)+']'
        lines.append(f"|H{v['horizon']}|{v['selected']}|{v['delta_mae']:+.3f}|{fmt(v['ci95_b3'])}|{fmt(v['ci95_b6'])}|{v['months_better']}|")
    lines+=['','若区间跨零，当前样本同时容许改善与退步。该抽样只衡量这 24 个月配对误差的不确定性，没有重复时期选择和模型选择过程；在制度突变时，未来的误差分布还会变化。']
    p.write_text('\n'.join(lines)+'\n',encoding='utf8')
if __name__=='__main__':main()

