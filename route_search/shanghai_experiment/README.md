# 上海浦东→洛杉矶｜检验提前两周采购的价格判断

**2026-11-30：合格买价为 0 周，上海预测金额待数据。** [上海样本覆盖核查](../shanghai_weekly/README.md)另列已查资料和缺哪项条件；意通达的四周订舱数字没有重量档，Rateseek 的 +500 kg 表只标更新月份。两者没有被改写成 500 kg+ 周度买价。[本次运行](readiness.json)保留门槛、日期与输入摘要；可直接对照[预先确定的评估办法](PROTOCOL.md)。

**时间与经营含义。** 每周一上海时间 10:00 决策，目标是 14 天后起的周一至周日出运。例如 12 月 7 日决策、12 月 21–27 日出运。预测的是货代届时向承运人、GSA 或批发商采购指定普货直飞产品的每计费公斤人民币成本。最近一次可见价是变化基数。预售锁价与目标周现货分开；网页卖价、运费区间中点、另一条航线和另一种费用范围均不拼入。

**输入。** 默认仅运行本项目复核的实际数据。每个 CSV 用 UTF-8、英文表头；程序只读本机、无需密钥或第三方包。测试用的临时合成数据不在实际月报或 CSV 里。下列规则也是接收新来源时的人工核对标准；仅改写列名不能把不合格报价变成合格价格。

| 文件 | 必须代表的事实 |
|---|---|
| [prices.csv](prices.csv) | 每行是某一出运周某一发布版本。每次输入只能有一个 `series_id`（固定供应方或样本面板、业务角色、服务、定义和聚合方式）与一个 `price_type`。两个可用类型：`weekly_spot_booked_buy_mean` 是当周临采、当周出运、整周结算后才可见的成交均价；`week_start_firm_spot_buy_offer` 是目标周周一10:00确实仍可订、针对当周出运、能核到已确定公斤数的现货报价。供应商现货不能称为全市场均价。两个类型各跑一次，不可合并。 |
| [locks.csv](locks.csv) | 同一 `series_id` 面板中，与目标周现货可直接对比的两周前可执行锁价，`price_type=firm_forward_lock`；`available_at ≤ 决策时刻 ≤ valid_until`。报价可订的同一确定货量填 `firm_kg`。周均价的该列留空。有多版时只用同一供应方当时可订的最新版。一个 `series_id` 不混卖方或定价方法。 |
| factors.csv | 默认读取同级 `shanghai_factors/factors.csv`（若存在），也能以 `--factors` 指定。表头为 `feature,reference_week,available_at,value,source_url,evidence_sha256,rights_ref`。接受 `usg_jet_usd_gal`（同一美国墨西哥湾航煤周序列，USD/美制加仑）、`cn_holiday_days`（目标周中国已公布放假日数，0–7）及 `pvg_lax_direct_flights`（目标周已公布计划直飞班数）。不填未公布的未来数据；仅缺因素的模型缺席。 |

两张报价表的 `departure_week` 均为出运周的周一，`buyer_role=freight_forwarder`，`spec_id=PVG-LAX-direct-general-500plus-fuel-security`：普货直飞、500 kg+、机场间、含燃油安检、不含目的地清关派送、人民币/计费公斤。`available_at` 填此版已可取得的带时区 ISO 时间；只有发布日期而无时刻时，按发布地当日结束换算，不以文件生成日或我们今天下载日回推当时可见性。须核实首个可获取版本，修订按新时间追加。来源页面、该版材料 SHA-256、允许建模的依据分别记 `source_url,evidence_sha256,rights_ref`。现货的 `firm_kg` 是该票可订的明确公斤数，不能把“500+”当作实际 10,000 kg 的舱位保证。

保证舱位的现货还须填写 `valid_until`，证明目标周一 10:00 落在供应商的可执行有效期内。例如同日 09:30 已发、10:00 仍有效且对应货量可订的报价可用，该周实值于 10:00 形成；周五新出的价格或 09:59 已失效的价格均不可替代周一的观测。每周选用一份符合既定供应商和产品定义的现货报价，不用更新网页上的周内报价覆盖周一快照。周成交均价的有效期留空，可以追加发布方的修订。

**运行。** 在本目录运行（Python 3.10+）。`--out` 可省略以打印结果；提供时只写新文件，避免改掉历史凭据。

```powershell
python weekly.py replay --as-of 2026-11-30T10:00:00+08:00
python -m unittest discover -s . -p test_weekly.py -v
```

达到 52 个训练周且有最近 26 个共同目标周后，回放输出逐周的决策日期、用于计算基数的可见出运周（`base_weeks`）、首次可见实际价及版本摘要、各方法训练期数、预测值与误差；另列窗口内未能评分的周。基准为上期价及近四个可见周均价。回归的价格、燃油、假日、二者组合、加运力逐项比较；`paired_factor_contrasts` 在相同目标周衡量增加某因素后 MAE 改变多少。旺季最严重低估采用目标周的 10–12 月，不覆盖时报为空。没有两端同量可执行的买价，不输出任何成本节约。遇到报价档停更或最近可见价过旧，已有回放和本周预测分别报告。

**前瞻登记与到期评分。** 下例展示已经满足门槛时的步骤；在真正的决策周一 10:00 后运行第一条。程序只使用当天 10:00 之前及当刻可见的信息，另记实际登记时刻，不能在之后几天冒充周一发出的预测。首次可核实的目标周初值到手后追加到同一序列，再执行第二条；实际未到仍给 `pending`。回执保存各方法的带符号金额误差、相对决策日基数的幅度误差及当初预测摘要。

```powershell
python weekly.py freeze --decision 2026-12-07 --prices prices.csv
python weekly.py score --record registered/forecast-20261207.json --prices prices.csv --out receipts/20261207.json
```

真正的周一登记会自动写入 [registered/](registered/) 下的 `forecast-YYYYMMDD.json`。经营页的真实上海预测使用该决策周的正式记录，不拿回放或用户自填的预算假设充当登记价格。登记内可读到 `predictions[selected]`（人民币/计费公斤）、`price_type`、基数、涨跌幅、真实登记时间，以及 `historical_comparison` 中同批目标周的所选规则与最近价误差。
