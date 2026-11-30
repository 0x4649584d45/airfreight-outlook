"use strict";
(async function () {
  const $ = id => document.getElementById(id);
  const base = "/route_search/chile_model/frozen_2026-11-30/";
  const read = async file => {
    const response = await fetch(base + file);
    if (!response.ok) throw new Error(file);
    return response.json();
  };
  const month = code => {
    if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(code)) throw new Error("month");
    return Number(code.slice(0, 4)) + " 年 " + Number(code.slice(5)) + " 月";
  };
  const signed = (v, digits) => (v < 0 ? "−" : v > 0 ? "+" : "") + Math.abs(v).toFixed(digits);
  try {
    const [f, m] = await Promise.all([read("forecast.json"), read("metrics.json")]);
    const key = f.selected, selection = {ridge:"岭回归", mean3:"最近三个可见月的均值"}[key];
    const point = f.prices[key], last = f.prices.last, delta = f.absolute_change_usd_per_gross_kg[key], pct = f.predicted_change_pct[key];
    const metric = m.recent[key], flat = m.recent.last;
    if (!selection || key !== m.selected || ![point,last,delta,pct,metric.mae,flat.mae].every(Number.isFinite) || metric.n !== flat.n) throw new Error("fields");
    $("targetLabel").textContent = month(f.target) + " 申报月均运费预测";
    $("price").textContent = point.toFixed(2);
    $("movement").textContent = "相对最新可见的" + month(f.latest_known_month) + "（" + last.toFixed(2) + " 美元/毛重公斤），预计变化 " + signed(delta, 2) + " 美元/毛重公斤（" + signed(pct, 1) + "%）。";
    $("asof").textContent = "预测冻结于 " + f.as_of + "，使用" + selection + "。";
    const [start, end] = m.recent_reference_months;
    $("errors").textContent = month(start) + "至" + month(end) + "的 " + metric.n + " 次历史预测中，每次只用当时可见的信息。所选方法平均绝对误差为 " + metric.mae.toFixed(2) + " 美元/毛重公斤。";
    $("baseline").textContent = "同样月份，沿用最近可见价格的平均绝对误差为 " + flat.mae.toFixed(2) + " 美元/毛重公斤。这些月份也用于选择预测方法；本次冻结预测仍待实际申报核验。";
    $("budget").textContent = metric.mae > Math.abs(delta)
      ? "可把预测价列入成本预算情景。历史平均误差（" + metric.mae.toFixed(2) + "）大于本次预计" + (delta < 0 ? "降幅" : "涨幅") + "（" + Math.abs(delta).toFixed(2) + " 美元/毛重公斤），预算仍宜保留价格不变的情景。"
      : "可把预测价与价格不变的情景并列，用于成本预算。";
    $("forecastDetail").hidden = false;
    $("loadForecast").hidden = true;
  } catch (_) {
    $("loadForecast").textContent = "本地冻结预测或误差文件暂不可读。请核对下方两个文件。";
  }
})();
