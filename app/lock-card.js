"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const dateField = $("decision"), day = 86400000;
  const coarse = new Intl.NumberFormat("zh-CN");
  const local = {qty:"10000", waiting:"40", offer:""}, example = {qty:"10000", waiting:"40", offer:"41"};
  const records=JSON.parse($("weeklyRecords").content.textContent);
  let demo = false, adopted="", savedManual="";
  const iso = time => new Date(time).toISOString().slice(0,10);
  function currentDecision(now) {
    const fields = new Intl.DateTimeFormat("en-GB",{timeZone:"Asia/Shanghai",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",hourCycle:"h23"}).formatToParts(now);
    const parts = Object.fromEntries(fields.map(({type,value})=>[type,value]));
    const time = Date.parse(parts.year+"-"+parts.month+"-"+parts.day+"T00:00:00Z");
    let elapsed = (new Date(time).getUTCDay()+6)%7;
    if (elapsed===0 && Number(parts.hour)<10) elapsed=7;
    return iso(time-elapsed*day);
  }
  function monday(value) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return null;
    const ts=Date.parse(value+"T00:00:00Z");
    return Number.isFinite(ts) && iso(ts)===value && new Date(ts).getUTCDay()===1 ? ts:null;
  }
  // Prices in fen and weight in 0.01 chargeable kg; round the batch difference once to fen.
  function fixed(field,min) {
    const value=field.value.trim(), match=/^(\d+)(?:\.(\d{1,2}))?$/.exec(value);
    const n=match ? BigInt(match[1])*100n+BigInt((match[2]||"").padEnd(2,"0")):null;
    const ok=n!==null && n>=min && !field.validity.badInput;
    field.setAttribute("aria-invalid",String(!ok));return ok?n:null;
  }
  function number(n) {
    const tail=(n%100n).toString().padStart(2,"0").replace(/0+$/,"");
    return coarse.format(n/100n)+(tail?"."+tail:"");
  }
  function render() {
    const ts=monday(dateField.value);
    const rec=ts===null?null:records[dateField.value];
    const match=rec && rec.start===iso(ts+14*day) && rec.end===iso(ts+20*day);
    if(adopted && adopted!==dateField.value){
      local.waiting=savedManual;adopted="";if(!demo)$("waiting").value=local.waiting;
    }
    const typeLabel=rec?.kind==="weekly_spot_booked_buy_mean"?"成交周均买价":"周初可执行即期买价";
    $("marketStatus").textContent=match?"上海两周采购价预测："+rec.point.toFixed(2)+" 元/计费 kg":"上海两周采购价预测：待观测";
    $("marketDetail").textContent=match
      ? rec.series+" · "+typeLabel+"。相对 "+rec.base_week+" 周的 "+rec.base.toFixed(2)+" 元，预计变化 "+(rec.pct>0?"+":"")+rec.pct.toFixed(2)+"%。登记于 "+rec.registered.slice(0,16).replace("T"," ")+"（上海时间）。"+rec.n+" 周历史回放平均误差：所选规则 "+rec.mae.toFixed(2)+"，沿用最近价 "+rec.last_mae.toFixed(2)+" 元/计费 kg。"
      : "所选决策周没有已核实的登记预测，待购价由情景指定。";
    $("adoptForecast").hidden=!match || demo;
    $("adoptForecast").disabled=!!adopted;
    $("adoptForecast").textContent=adopted?"已采用当期预测":"将当期预测用作待购价";
    dateField.setAttribute("aria-invalid",String(ts===null));
    if(ts===null) $("week").textContent="请选择一个周一";
    else {
      const first=document.createElement("span"),last=document.createElement("span");
      first.textContent=iso(ts+14*day);last.textContent="至 "+iso(ts+20*day);
      $("week").replaceChildren(first," ",last);
    }
    const qty=fixed($("qty"),50000n), waiting=fixed($("waiting"),1n);
    const blank=$("offer").value==="" && !$("offer").validity.badInput;
    const offer=blank?null:fixed($("offer"),1n);
    if (blank) $("offer").setAttribute("aria-invalid","false");
    $("resultMode").textContent=demo?"演示 · 两个价格均为假设":(blank?"本机试算 · 尚未输入锁价":"本机试算 · 锁价为本人输入")+(adopted?"，待购价采用当期登记预测":"，待购价为假设");
    $("math").textContent="";
    if(ts===null || qty===null || waiting===null || (!blank && offer===null)) {
      $("resultTitle").textContent="请核对输入";
      $("major").textContent="—";
      $("outcome").textContent=ts===null?"决策日须为周一。":qty===null?"该重量档需至少 500 计费公斤；请输入正数，最多两位小数。":waiting===null?"请输入大于零的待购价假设，最多两位小数。":"锁价须为正数（最多两位小数），也可留空。";
      return;
    }
    if(blank) {
      $("resultTitle").textContent="锁价与待购成本相等的临界价";
      $("major").textContent=number(waiting)+" 元/计费 kg";
      $("outcome").textContent="以目标周待购价假设计算，低于此价锁定可少付运费，高于此价则要为保障舱位额外付费。";
      return;
    }
    const diff=offer-waiting, absolute=diff<0n?-diff:diff;
    const gap=(absolute*qty+50n)/100n;
    $("resultTitle").textContent=diff>0n?"现在锁定，这批货的运费多付":diff<0n?"现在锁定，这批货的运费少付":"两种方案的运输费相同";
    $("major").textContent=number(gap)+" 元";
    $("outcome").textContent=diff>0n?"主管可把这笔溢价与保障该周舱位的价值比较。":diff<0n?"按当前待购价假设，提前锁定较便宜。":"按当前待购价假设，可根据舱位保障和履约条件选择。";
    $("math").textContent="每公斤"+(diff>0n?"多付 ":diff<0n?"少付 ":"价差 ")+number(absolute)+" 元 × "+number(qty)+" 计费公斤；盈亏临界价 "+number(waiting)+" 元/计费 kg。";
  }
  function setMode(next) {
    demo=next;
    $("localMode").setAttribute("aria-pressed",String(!demo));$("demoMode").setAttribute("aria-pressed",String(demo));
    $("modeNote").textContent=demo?"示例用 10,000 公斤、40 元待购、41 元锁价比较。":"将待购价改为你的预算假设，再按需填入能锁定目标周的同口径买价。";
    $("offerLabel").textContent=demo?"示例锁价":"手头可执行的锁价（选填）";
    for(const id of Object.keys(local)) {$(id).value=(demo?example:local)[id];$(id).readOnly=demo;}
    render();
  }
  for(const id of Object.keys(local)) $(id).addEventListener("input",()=>{
    if(!demo){local[id]=$(id).value;if(id==="waiting")adopted="";}render();
  });
  $("adoptForecast").addEventListener("click",()=>{
    if(demo || $("adoptForecast").hidden || adopted) return;
    savedManual=local.waiting;adopted=dateField.value;
    local.waiting=records[adopted].point.toFixed(2);$("waiting").value=local.waiting;render();
  });
  dateField.addEventListener("input",render);
  $("localMode").addEventListener("click",()=>setMode(false));
  $("demoMode").addEventListener("click",()=>setMode(true));
  dateField.value=currentDecision(new Date());setMode(false);
})();
