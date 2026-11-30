# 香港→美国：从一次历史误判，到一条可前瞻评分的判断

2026-11-23 上海。下面使用 WorldACD 月报第 1 页 Hong Kong to USA 栏的含费实际收益（美元/计费公斤）。它反映市场月度收益，不是某货代可成交的采购价。引用少量原始报告事实用于对照；商业历史库的复制、训练及发布权限另行核实。

**研究规则。** 在月报发布之后，用图中最近两个月的变动方向做一个可以被推翻的预测。变动高于 +2% 判涨，低于 −2% 判跌，含两端的中间区域判平。目标是作决定后的下一个日历月，相对决定时最新公布的月份；决策时一般相隔一个尚未出完整月报的月份。对照规则永远报平。阈值沿用已有项目，未据以下实例选参。

| 情况 | 当时能看到什么 | 何时知道结果 |
|---|---|---|
| **失败实例，回顾性选取**。模拟决策日 2026-01-23，目标 2026-02，相对 2025-12 | [1 月 20 日发布的 12 月报](https://www.worldacd.com/wp-content/uploads/2026/01/WorldACD-Air-Cargo-Market-Data-Dec25.pdf)显示 11→12 月从 5.77 到 6.15，机械规则会判涨。 | [3 月 20 日发布的 2 月报](https://www.worldacd.com/wp-content/uploads/2026/03/WorldACD-Air-Cargo-Market-Data-Feb26.pdf)给出 4.96，比 6.15 低 19.35%。动量判涨与恒平都判错；市场变化方向反转。这个实例是在结果已知时挑选，用于检查规则如何失败，不计作事前业绩。 |
| **真实登记**。2026-11-23 做决定，目标 2026-12，相对 2026-10 | [11 月 18 日发布的 10 月报](https://www.worldacd.com/wp-content/uploads/2026/11/WorldACD-Air-Cargo-Market-Data-Oct26.pdf)显示 9→10 月从 6.73 到 7.15，涨约 6.24%。依同一规则登记“涨”。 | 以未来首份可核实的同口径 12 月报确认。当发布值精确到美分时，7.30 及以上判涨、7.01–7.29 判平、7.00 及以下判跌。11 月月报可更新经营安排，但不替换基准或原预测。 |

**为什么经营动作不能直接照搬“涨”。** 以 10 月市场收益 7.15 仅作算例：若假定能以高 3% 的价格保障一部分货量，假设保障价是 7.3645；如果以后市场到 7.30，方向判对，但提前保障的这部分依旧比临采贵。临采价、货量兑现、未使用舱位的处理和逾期损失各自影响选择。无法观察可靠临采价或缺舱概率时，报告盈亏平衡条件，不报告企业节省额。11月初[亚太赴美周报](https://www.worldacd.com/trend-reports/weekly/worldacd-weekly-air-cargo-trends-2026-week-45/)同时见价格上升、货量减弱；它是经营背景，不是本条香港判断的实值。

**核验与更新。** 每月到 [WorldACD Yields/Rates](https://www.worldacd.com/trends/yields-rates/) 查看最新公开样本，按 PDF 内的出版日和栏名识别版本；首次匹配实值另存回执，同期后续修订保留原回执、单列说明。完整月报缺席时，保留待核验。不要从走势图像估读未标注的月值，不与 BAI34、香港→美国西岸即期价或中国大陆→美国均价拼接。

研究员先将下列 PowerShell 中的占位符替换成亲自核过的值。未加 `--record` 只预览；核实来源后再加该参数，首份回执保存在 `outlook/receipts`。没有到期证据时不要执行登记。页面下次重新读取即可反映核验状态。
```powershell
python outlook/score.py --issue hk-2026-12 --series "WorldACD:Hong-Kong-to-USA:monthly-actual-yield-including-charges:USD/kg" --period 2026-12 --amount "<12月实际值>" --published "<PDF出版日 YYYY-MM-DD>" --url "<WorldACD原始PDF完整HTTPS链接>"
```

[本期判断及对照](../outlook/2026-11-23-hkg.json) · [历史策略实验](../decision/result.json)
