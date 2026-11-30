# 月度研究操作

在项目根目录运行（Python 3.10+，NumPy）：

```powershell
python -m unittest discover -s tests -p test_research.py -v
python -m research.run --as-of 2026-11-10
```

输入和输出均为本地文件。默认读取 `data/market.csv` 和可选的 `data/external.csv`、`data/hs2.csv`；只有满足样本要求且产生完整结果才生成 `research/results.json` 和 `research/REPORT.md`。数据不完整时保留原始错误信息，勿将旧输出当作刷新成功。

- market：`month,cost_usd_kg,air_charges_usd,air_weight_kg`，每个月一行，成本比率为总费用 USD／实际重量 kg。拒绝重复月份，封存期须含连续 24 个目标月。
- external：`month,jet_usd_gal,asia_inbound_index,cny_per_usd`；缺项允许留空。汇率为 1 USD 对应人民币金额；亚洲入境指数使用原始指数水平，月对数变化另用于对照分析。
- hs2：`month,hs2,air_charges_usd,air_weight_kg`，月份与品类的组合须唯一。基期固定权重；每期同时报告固定篮子覆盖当月实际重量的比例。
- 发布时间：可附加 ISO 日期列 `release_date` 或变量专属的 `<列名>_release_date`。缺少实际日期时采用报告所列保守滞后。已修订的历史值无法恢复早期版本；结果是伪实时评估。
- 独立评估：截至首个封存预测起点以前的历史误差确定模型，之后逐月获得新数据、重训系数、更新区间。24 个封存目标月对所有候选方法一致。
- 市场研究和采购规则使用同一个汇总成本基准。单票报价、合约可获得性、承运人或航班层级成本，均需有授权的业务明细才能验证。

报告以生成时的观察截止日为准。若样本止点落后请求日期超过四个月，只输出最后样本月附近的历史重放。真实数据与合成测试用例分别位于 data 与 tests。

独立的当前宏观桥接实验使用 `python -m research.bridge --as-of 2026-11-10`，生成 `research/bridge.json` 和 `research/CURRENT.md`。它把历史决策者可见的中国目标序列人为截短，直至与今天面对的实际档案缺口相同，再评估仅使用宏观信息的模型。三种对照也受到同样限制。两份 JSON 的 `forecast` 分别属于档案时点和当期宏观实验，客户端应展示各自的 `as_of`、输入月份与诊断。

`data/trade_calendar.csv` 可提供 Census 月份级发布日期；`data/bls_releases.csv` 可提供带实际发布日期的亚洲入境指数，覆盖数据镜像未及时更新的月份。发布日期只用于相应指标。
