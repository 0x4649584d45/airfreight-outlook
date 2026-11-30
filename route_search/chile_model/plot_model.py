"""Optional figure generator; run only after the numerical replay (matplotlib)."""

import csv
import json
import sys
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm


def draw(directory, output):
    with (directory/'recent.csv').open(encoding='utf-8') as f:
        rows=list(csv.DictReader(f))
    m=json.loads((directory/'metrics.json').read_text(encoding='utf-8'))['recent']
    point=json.loads((directory/'forecast.json').read_text(encoding='utf-8'))
    chosen=point['selected']
    font=next((s for s in ('Microsoft YaHei', 'Noto Sans CJK SC', 'SimHei') if s in {f.name for f in fm.fontManager.ttflist}),None)
    if font:plt.rcParams['font.family']=font
    plt.rcParams['axes.unicode_minus']=False
    fig,(ax,rank)=plt.subplots(1,2,figsize=(12.1,4.8),gridspec_kw={'width_ratios':[2.5,1]})
    fig.subplots_adjust(left=.067,right=.965,bottom=.20,top=.77,wspace=.34)
    fig.text(.067,.92,'圣地亚哥 → 迈阿密：月末预测下月的申报运输费',fontsize=18,color='#152f40',weight='bold')
    fig.text(.067,.837,'DDP 美元计价样本  ·  美元 / 毛重公斤  ·  左侧每次预测只用当时已经公布的月档',fontsize=10.8,color='#4b6269')
    for a in (ax,rank):
        a.spines[['right','top','left']].set_visible(False)
        a.spines['bottom'].set_color('#c6cecf')
        a.tick_params(axis='both',length=0,pad=6,color='#667e89',labelcolor='#405762')
        a.set_axisbelow(True)
    ax.grid(axis='y',color='#dbe5e6',lw=.7)
    selected=[r for r in rows if r['method']==chosen]
    dates=[date.fromisoformat(r['target']+'-01') for r in selected]
    ax.plot(dates,[float(r['actual']) for r in selected],c='#243e51',marker='o',lw=2,ms=4,label='后来公布的实际值')
    ax.plot(dates,[float(r['predicted']) for r in selected],c='#008275',marker='o',lw=1.7,linestyle='--',ms=3,label='本次所选规则的历史回放')
    d=date.fromisoformat(point['target']+'-01');p=point['prices'][chosen]
    ax.scatter([d],[p],marker='D',color='#ce6a31',s=40,zorder=6)
    ax.annotate(f'12月待核 {p:.2f}',(d,p),xytext=(-3,15),textcoords='offset points',ha='right',color='#954312',fontsize=9)
    ax.legend(loc='upper left',fontsize=8.5,frameon=False,ncol=2)
    ax.margins(y=.20,x=.045);ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(2,4,6,8,10,12)));ax.xaxis.set_major_formatter(mdates.DateFormatter('%y-%m'))
    labels={'last':'最近可见月','mean3':'三期均值','year_ago':'去年同月','ridge':'价格 + 季节','ridge_cohort':'再加货物组合'}
    methods=sorted(m,key=lambda key:m[key]['mae'])
    vals=[m[key]['mae'] for key in methods]
    colors=['#007d73' if key==chosen else '#9fb2b9' for key in methods]
    rank.barh(range(len(vals)),vals,color=colors,height=.56)
    rank.set_yticks(list(range(len(vals))),[labels[key] for key in methods],fontsize=9.5);rank.invert_yaxis()
    rank.set_xticks([]);rank.spines['bottom'].set_visible(False);rank.set_xlim(0,max(vals)*1.28)
    for i,v in enumerate(vals):rank.text(v+.012,i,f'{v:.3f}',va='center',fontsize=9,color='#304f5e')
    rank.set_title('同一组 12 个月：平均绝对误差',loc='left',fontsize=11,pad=12,color='#304f5e')
    fig.text(.067,.052,'来源：智利国家海关出口申报。右栏每公斤误差越小越好；12 月预测另行登记，尚未评分。',fontsize=8.8,color='#647880')
    fig.savefig(output,dpi=140,facecolor='white');plt.close(fig)


if __name__=='__main__':
    draw(Path(sys.argv[1]), Path(sys.argv[2]))
