# 香港→美国：2026 年 12 月的数值预测

**11 月 30 日研究读数：7.36 美元/计费公斤。** 预测对象是 WorldACD 报告的香港赴美全部市场月度含费收益。以 11 月 18 日公布的 10 月值 7.15 为基准，12 月预估增加 0.21 美元，涨 2.94%。11 月完整值仍未知，因此这是 12 月相对 10 月的累计变化。11 月 23 日的方向登记保留原样；7.30 是那条判断命中的最低美分读数，新预测 7.36 是单独登记、将按金额误差核验的数值。

| 规则 | 预估 12 月 | 相对 10 月 |
|---|---:|---:|
| 沿用最近值 | 7.15 | 0.00 |
| 本期研究读数：最近绝对变动延续一半 | 7.36 | +0.21 |
| 最近绝对变动全部延续 | 7.57 | +0.42 |

[10 月月报第 1 页](https://www.worldacd.com/wp-content/uploads/2026/11/WorldACD-Air-Cargo-Market-Data-Oct26.pdf)把 9 月和 10 月列为 6.73、7.15。两者差 0.42；本期研究规则只计算一次 `7.15 + (7.15 − 6.73)/2`，没有把一个月的增长复利延伸两个月。选择一半仅是“近期上涨可能部分延续”的保守假设；当前数据无法估计延续比例。三行是三个规则的分歧，不是统计区间。

**一次有结果的反例。** 复用上期已经回顾过的材料：[2025 年 12 月月报](https://www.worldacd.com/wp-content/uploads/2026/01/WorldACD-Air-Cargo-Market-Data-Dec25.pdf)在 2026 年 1 月 20 日公布，前月 5.77、当月 6.15。模拟 1 月 23 日站在当时看 2 月，三条规则分别给出 6.15、6.34、6.53。[2026 年 2 月月报](https://www.worldacd.com/wp-content/uploads/2026/03/WorldACD-Air-Cargo-Market-Data-Feb26.pdf)随后公布 4.96，对应绝对误差为 1.19、1.38、1.57 美元/kg。它是事后选择的一例失败，尚不能告诉货代典型误差多大。现阶段没有可报告的同航线预测区间或可靠误差上限。

**事后怎么评分。** 取目标月首次核实的同源含费收益，按已登记的数值逐一计算“预测 − 实际”、绝对误差、相对沿用最近值的误差改善。一个涨跌判断即使命中也有金额误差。例如实值假设为 7.30，本规则高估 0.06，沿用最近值低估 0.15。研究员先按 [同源回执程序](../docs/HKG_CASE.md)人工核对及登记 12 月实际值，再运行：
```powershell
python magnitude/forecast.py --score outlook/receipts/20261123-HKG-US-WACD-M12.json
```
正常核验最早在 2027 年 1 月 1 日后，且需收到同源报告。在此之前不生成实值或回执。

**获得连续同口径历史后的实证入口。** [发布方条款 §6](https://www.worldacd.com/terms-conditions/)对系统性采集设有限制。本目录仅引用项目已记录的个别公开事实。若取得有研究授权的同一序列，先用有日期的完整版本记录进行本地回放。至少应包含列 `series,period,available_on,value_usd_per_kg,source_reference`。每个观察月可有多次不同日期的修订，日期精确到天则只允许使用决策日前已发布的版本，实际目标取第一份提供的版本（输入者须自查是否真为首发）。每月末预测下一自然月，相对前一个观察月。缺观察、错系列或同日重复版本不能填造。给定同一测试窗，工具比较三种固定规则、以及将上年同期两月价差加在当前基准上的季节规则。逐项提供共同样本数、同月朴素基准、金额 MAE、RMSE、偏差以及涨幅的平均绝对百分点误差。连续序列尚未接入时，工具本身不产生历史成绩。

本地授权说明 JSON 需含 `series`（同 [结果 JSON](result.json)）、`research_use: true` 和 `reference`（实际协议或自有数据依据）；它只记录依据，不代授数据权。私有文件置于 `magnitude/private/`。以下时间范围是命令示例，必须按合同、数据覆盖和事先选定的留出窗明确设定。
```powershell
python magnitude/licensed.py --data magnitude/private/yields.csv --grant magnitude/private/grant.json --start 2025-11 --end 2026-10 --as-of 2026-11-30
```

离线复算本期登记用 `python magnitude/forecast.py`，测试用 `python -m unittest discover -s magnitude`；不需要商业 API。原始登记文件 [contract.json](contract.json) 与 [result.json](result.json) 记录本次数值规则、来源和待评分点预测。
