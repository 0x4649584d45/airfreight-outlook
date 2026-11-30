const $=id=>document.getElementById(id);
const escapeText=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const e=escapeText, fmt=(x,d=3)=>Number(x).toFixed(d), pct=x=>fmt(100*x,0)+"%";
const signed=(x,d=2)=>Number(x)>0?"+"+fmt(x,d):fmt(x,d);
function link(href,label){let u;try{u=new URL(href,location.origin)}catch{return e(label)}
  if(!(u.origin===location.origin||u.protocol==="https:"))return e(label);
  return `<a href="${e(u.href)}">${e(label)}</a>`;}
const links=(items)=>'<p class="links">'+items.map(([a,b])=>link(a,b)).join("")+'</p>';
const box=(title,body)=>`<section class="card"><h3>${e(title)}</h3>${body}</section>`;
const p=(s)=>`<p>${e(s)}</p>`;
function hero(t,s,body,wait=false){return `<section class="hero ${wait?"wait":""}"><span class="status">${e(s)}</span><h2>${e(t)}</h2>${body}</section>`;}
const table=(hdr,rows)=>`<div class="table"><table><thead><tr>${hdr.map(x=>"<th>"+e(x)+"</th>").join("")}</tr></thead><tbody>${rows.map(row=>"<tr>"+row.map(x=>"<td>"+e(x)+"</td>").join("")+"</tr>").join("")}</tbody></table></div>`;
let state,mode="market";
const airlines={CN:"中国 → 美国",PVG:"上海浦东 → 美国",HKG:"香港 → 美国"};
function magnitude(m){
 const a=m.record,t=m.realized,h=a.historical;
 const status=t?"已取得同源实值":m.status==="awaiting_actual"?"目标月已结束，等待同源实值":"已登记，待目标月实值";
 let body=hero("香港赴美："+Number(a.target_period.slice(-2))+" 月含费收益估计 "+fmt(a.point_usd_per_kg,2)+" 美元／计费公斤",
    a.issue+" 待验证的动量估计　／　"+status,p("相对 "+Number(a.baseline_period.slice(-2))+" 月市场含费收益 "+fmt(a.baseline_usd_per_kg,2)+" 美元／计费公斤，变化为 "+signed(a.change_usd_per_kg)+" 美元／计费公斤（"+signed(a.change_pct)+"%）。")+p(a.method)+
    p("经营预算先参考最近公布的 "+fmt(a.benchmark_usd_per_kg,2)+" 美元／计费公斤。若近期涨幅完整延续，压力情景为 "+fmt(a.rules_usd_per_kg.full_recent_change,2)+" 美元／计费公斤。"),m.status==="awaiting_actual");
 if(h){
  const one=Number(h.n)===1;
  let evidence=p(h.note)+(one?p(h.target.slice(0,4)+" 年 "+Number(h.target.slice(-2))+" 月：规则估计 "+fmt(h.point_usd_per_kg,2)+"，同源实值 "+fmt(h.actual,2)+" 美元／计费公斤。"):"");
  if(h.n>0 && h.mae_usd_per_kg!=null && h.benchmark_mae_usd_per_kg!=null){
   evidence+=table([one?"回顾实例（1 期）":"历史对照（"+h.n+" 期）",one?"绝对误差（美元／计费公斤）":"平均绝对误差（美元／计费公斤）"],
      [["幅度规则",fmt(h.mae_usd_per_kg,2)],["沿用最近值",fmt(h.benchmark_mae_usd_per_kg,2)]]);
  }
  evidence+=p(a.interval?"该预测区间为 "+fmt(a.interval.lower,2)+"–"+fmt(a.interval.upper,2)+" 美元／计费公斤。":"可比回放不足以估计可靠的预测区间。");
  body+=box("同航线的历史误差",evidence);
 }
 if(t)body+=box("到期核验",p("同源实值 "+fmt(t.actual,2)+" 美元／计费公斤。预测减实际为 "+signed(t.error)+"；绝对误差 "+fmt(t.absolute_error,2)+"，沿用最近值的绝对误差 "+fmt(t.benchmark_absolute_error,2)+" 美元／计费公斤。")+link(t.source,"核验所用原始资料"));
 body+=links([["/magnitude/result.json","幅度预测原记录"],["/magnitude/README.md","方法与复算"],["/docs/MAGNITUDE_SOURCES.md","数据来源与可得性"],["/regional/README.md","另看：亚洲入美区域指数回放"]]);
 return body;
}
function market(){
 const route=$("route").value, horizon=$("horizon").value, committed=$("scenario").value==="committed";
 const hk=route==="HKG", candidate=state.access?.routes?.find(x=>x.origin_airport===route);
 const unit=hk?"美元／计费公斤（含费收益）":"美元／公斤（月均市场价）";
 const m=horizon==="month"?(hk?state.hong_kong:route==="CN"?state.china:null):null;
 const scope=airlines[route]+" · "+$("horizon").selectedOptions[0].text;
 let h="";
 if(m){
  const r=m.record, base=Number(r.baseline_usd_per_kg), band=Number(r.band_pct)/100;
  const isWaiting=m.status==="awaiting_actual", done=m.status==="resolved";
  const st=done?"已取得同源实值":isWaiting?"目标期结束，等待同源实值":state.viewed_on.slice(0,7)<r.target_period?"前瞻判断，目标月未开始":hk?"前瞻判断，目标月进行中":"当月判断待核验";
  const title=hk?"香港出港赴美：12 月含费收益预期高于 10 月基准":"中国出港赴美：11 月市场均价预期上涨";
  const measured=hk&&state.magnitude;
  if(measured)h+=magnitude(measured);
  if(measured)h+='<details class="card"><summary>11 月 23 日的涨跌判断及评分门槛</summary>';
  h+=hero(title,scope+"　／　"+st,p(`发出日 ${r.issue}（距查看日 ${m.age_days} 天）。比较 ${r.target_period} 与 ${r.baseline_period} 的同源月度数据。基准 ${fmt(base,2)} ${unit}，预判较基准上涨超过 ${r.band_pct}%。`)+
        (done?p("核验：同源实值 "+m.receipt.actual_usd_per_kg+"，判断"+(m.receipt.hit?"命中。":"未命中。"))+link(m.receipt.source,"评分使用的原始发布"):
         isWaiting?p(m.receipt_warning?"该判断现供复盘；现有回执尚未通过核对，继续等待可确认的同源结果。":"该判断现供复盘；目标期已结束，尚未记录同源结果。"):p(hk?"10 月是发出判断时采用的已知基期。这里衡量 12 月相对 10 月的变化，不能解读成 12 月环比。":"这份 11 月 10 日记录使用了月初信息，保持当时的判断和依据。")),isWaiting);
  const labels=hk?["原始市场资料","市场旁证"]:["WorldACD 月度价格与货量","Navia 运力观察"];
  h+=box("判断依据",p(hk?"WorldACD 11 月 18 日发布的月报显示，香港赴美含费收益由 9 月的 6.73 升至 10 月的 7.15 美元／计费公斤。采用最近两个月的方向，同时登记“维持 7.15 不变”作对照；两种判断用同一份 12 月实际值评分。":"WorldACD 报告称中国赴美 10 月价格环比上升 7%，同向货量约增 8%。Navia 对 11 月该航线的舱位观察为均衡，因而支持有明确交付承诺的选择性保障。"));
  h+=box("到期怎样核验",p(`按 ${r.band_pct}% 阈值区分涨、平、跌；${r.first_possible_resolution} 起，以首个可核实的同市场、同指标月度实值评分。两端边界 ${fmt(base*(1-band),4)}–${fmt(base*(1+band),4)} 均归入持平。`)+
      links([[hk?"/outlook/2026-11-23-hkg.json":"/outlook/2026-11-10.json","原始判断及口径"],...r.evidence.map((u,i)=>[u,labels[i]||"来源 "+(i+1)])]));
  if(measured)h+='</details>';
  const action=committed?"先核实尚未覆盖的承诺量、可兑现舱位和追加成本。市场价格走强时，优先保障有硬性交期的货量。":"将已落实与待确认货量分开，先核对改期或取消条件；增量货源尚未锁定时保留采购弹性。";
  h+='<div class="grid">'+box(isWaiting||done?"当时的经营取舍":"适合这一类货量的动作",p(action))+box("什么情况应重看",p(hk?"若同航线收益回落、可售运力增加或出运货量转弱，需重估提前保障的理由。":"需同时观察货量、同向舱位与价格。运力回升、货量转弱或原市场价格下行，都会削弱上涨理由。"))+'</div>';
 }else{
  const l=horizon==="2w"?"两周":horizon==="4w"?"四周":"月度";
  h+=hero(airlines[route]+"："+l+"方向待研究",scope+"　／　暂无该组合的已登记判断",p("本期没有可以用于这个市场和期限的同口径预测。市场资料用于了解环境，不据此给出涨跌或锁舱比例。"),true);
  h+=box("当前能做的经营判断",p(committed?"按已承诺的交付日盘点可兑现舱位，再向既有渠道核对保障溢价。":"先管理需求未落实时的取消与改期成本，待同航线证据更充分再调整采购。"));
 }
 if(candidate){
  h+=box("机场证据",p(candidate.observation_note||"已梳理公开来源。")+
       (candidate.observation_url?link(candidate.observation_url,"查看观察原文"):"")+
       p(`本轮取得可用于回测的 ${e(candidate.code)} 同口径周值：${candidate.comparable_weeks_acquired??0} 个。`)+links([["/docs/LANE_ACCESS_2026-11-23.md","周价数据核验报告"]]));
 }
 h+=researchLinks();return h;
}
function researchLinks(){return '<details class="card"><summary>研究与复算</summary>'+links([["/experiment/README.md","亚洲入美指数：回测与基准"],["/decision/README.md","24个月预算情景回放"],["/route-study.html","上海样本与智利预测"]])+'</details>';}
function study(){
 const d=state.replay,s=d?.scenarios.find(x=>x.id===$("scenario").value);
 if(!s)return hero("历史策略回放尚未载入","研究资料",p("请在工作区运行 python decision/replay.py 后刷新。"),true);
 const names=Object.fromEntries(s.strategies.map(a=>[a.id,a.name]));
 const risk=s.risk_preferences.find(r=>r.tail_weight===Number($("risk").value));
 const win=names[risk.best_strategy], n=d.period.n, f=risk.fee_ceiling;
 let h=hero(`该历史情景成本最低：${win}`,`历史回放 · 下一日历月 · ${d.period.start} 至 ${d.period.end}（${n} 个月）`,
     p(`${s.name}，设保障溢价为 ${s.premium_pct}%。每月计划 1 毛重公斤，实际出运 ${s.realized_kg} 公斤；预留后未出运部分仍付费。数据是中国原产空运入美海关运保杂费／毛重代理，策略成本依据公开假设模拟。`));
 h+='<div class="grid">'+box("为预测付费的条件",p("在选定成本取舍下，与两种简单策略中的较优者比较，按信号调整能多承受的每公斤费用上限为 "+fmt(f,4)+" 美元。")+
     p(f>0?"新增信号的等效单位费用超过该数值时，这一历史样本给出的优势便消失。":"历史样本里目前没有正的付费空间。"))+
     box("什么会改变选择",p("实际货量兑现率、保障溢价、收回或转售舱位的能力都会改变结果。此处比较同一批月份，并假设未保障部分总能按代理价补足；履约罚金与缺舱概率未纳入。"))+'</div>';
 h+=box("三种采购规则",table(["策略","平均成本","最贵三月均值","平均保障比例"],s.strategies.map(x=>[x.name,fmt(x.mean_cost,4),fmt(x.tail_cost,4),pct(x.mean_lock_share)]))+
   p("成本单位：美元／实际出运毛重公斤。每种策略选其自身最贵的三个月。页面列出的是历史情景成本，市场页的运价单位另行标示。"));
 const failed=s.months.reduce((a,b)=>b.costs.signal-b.costs.spot>a.costs.signal-a.costs.spot?b:a);
 h+=box("一次值得复盘的月份",p(`${failed.target}：按信号保障 ${pct(failed.signal_share)}，每实际出运毛重公斤的模拟成本为 ${fmt(failed.costs.signal)} 美元，临采为 ${fmt(failed.costs.spot)} 美元。这是按信号策略相对临采额外成本最高的月份；可从下表核对事前与事后数值。`));
 h+='<details class="card"><summary>查看全部 '+n+' 个月与复现方法</summary>'+table(["目标月","决策时点","当时基准","次月估计","实际代理值","锁舱假设价","临采成本","固定成本","信号成本"],s.months.map(x=>[x.target,x.origin_as_of,fmt(x.base),fmt(x.forecast),fmt(x.actual),fmt(x.lock_quote),fmt(x.costs.spot),fmt(x.costs.fixed),fmt(x.costs.signal)]))+
       links([["/decision/README.md","方法、费用与假设"],["/decision/result.json","逐月结果 JSON"]])+'<p>独立复算：<code>python decision/replay.py</code></p></details>'+researchLinks();
 return h;
}
function render(){
 const isMarket=mode==="market";
 $("marketTab").setAttribute("aria-pressed",String(isMarket));$("researchTab").setAttribute("aria-pressed",String(!isMarket));
 $("routeLabel").hidden=$("horizonLabel").hidden=!isMarket;$("riskLabel").hidden=isMarket;
 $("horizon").options[0].text=$("route").value==="HKG"?"12 月相对 10 月":"当月均价";
 $("content").innerHTML=isMarket?market():study();
}
async function init(){
 try{
  const res=await fetch("/api/outlook",{cache:"no-store"});if(!res.ok)throw Error(res.status);
  state=await res.json();$("clock").textContent="查看日 "+state.viewed_on+" · 上海";$("controls").hidden=false;
  if(state.magnitude)$("route").value="HKG";
  $("load").hidden=true;
  $("marketTab").onclick=()=>{mode="market";render()};$("researchTab").onclick=()=>{mode="study";render()};
  $("route").onchange=()=>{$("horizon").value=$("route").value==="PVG"?"2w":"month";render()};
  for(const id of ["horizon","scenario","risk"])$(id).onchange=render;
  render();
 }catch(err){$("load").hidden=false;$("load").textContent="本地数据未能完整显示。请核对服务和数据文件，再刷新。";console.error(err)}
}
init();
