# 浦东、香港对美运价：数据准入与月度替代
核验日期：2026 年 11 月 23 日，上海。[机器可读清单](../data/lane_access.json)

**决策：本轮把香港→美国的公开月度含费收益用于新的前瞻案例；浦东和香港的周度综合价仍待许可历史。** 月度样本能确定一个明确、可等同源实值来核验的目标；收集更多历史后再检验预测能力。三年指本项目设想的两年开发加一年留出的设计，不是供应商可用历史的断言。

|候选及频率|实际读到的内容|历史回测判断|
|---|---|---|
|BAI84，上海浦东→美国；BAI34，香港→美国，每周 USD/kg|[Baltic 官方目录](https://www.balticexchange.com/en/data-services/market-information0/air-freight-services.html)及[方法手册 v1.5](https://www.balticexchange.com/content/dam/balticexchange/consumer/documents/Baltic%20Air%20Freight%20Guide%20v1.5%20.pdf)列出始发地、目的市场、单位及一般货物定义。§4.2.1 说明，供应商周一上传之前周一至周日的货运记录；这不能证明周一上海开会之前已有该周结果。|两条各取得 **0 个可作历史实验的同口径周值**。首末观测周、实际缺周和逐期首次可见时间未知。[TAC Dashboard](https://dashboard.tacindex.com/dashboard)在本次公开页面读取中未给出历史数列。[Baltic 公告](https://www.balticexchange.com/en/news-and-events/news/member-news/2026/Baltic-Exchange-to-decommission-XML-feeds-and-transition-to-Baltic-Market-Data-API.html)指向客户使用的 Market Data API。|
|香港→美国月度；WorldACD 含费实际收益|[公开样本入口](https://www.worldacd.com/trends/yields-rates/)链接到[10 月报告第 1 页](https://www.worldacd.com/wp-content/uploads/2026/11/WorldACD-Air-Cargo-Market-Data-Oct26.pdf)，11 月 18 日出版。香港至美国 9 月 **6.73**、10 月 **7.15 USD/kg**。页面标的是 Hong Kong to USA 和含费收益。|有精确读数和本次报告的公开日期。报告还有14个月走势图，图中未标出的点不量图补值。本期页里回列的 9 月数不能据此视为 9 月末已知。可作为香港市场独立月度判断的基准；样本长度及授权不足以支持开放发布的三年周度实验。|
|中国→美国月均价，WorldACD|[第 44 周](https://www.worldacd.com/trend-reports/weekly/worldacd-weekly-air-cargo-trends-2026-week-44/)在 11 月 9 日披露 10 月值。11 月 10 日登记的判断见[原记录](../outlook/2026-11-10.json)。[第 45 周](https://www.worldacd.com/trend-reports/weekly/worldacd-weekly-air-cargo-trends-2026-week-45/)给出 11 月 2–8 日亚太至美国的运价/货量发展。|截至核验日 11 月还未结束。国家月均、香港月度含费收益、亚太周度指标分别评分；后两者不用于解决原判断。|

**两次回到发布者原文的检查。** [意通达 7 月北美报告](https://globalunited.com.cn/news_view.asp?id=33)列出自有订舱：浦东→洛杉矶直飞、500 kg 以上，人民币 37–44 元/kg。小标题说月度均值，表前说明却指向 7 月下旬，而且内容是区间；发布时间在该页未核实，故不把中点充作浦东对美当时已知的市场价。[TAC 11 月 5 日评论](https://www.tacindex.com/air-freight-rates-costs-latest-november-2026/)给出 10 月 30 日香港→美国西岸日度即期 56.99 港元/kg。它具有明确日期和市场，但不同于以美元计价的每周对美一般货物综合价格。两项是公开报道的单项事实，没有作为训练集接入。

**可取得的替代产品。** [Air Freight Data 香港→洛杉矶 2015–2024 产品](https://airfreightdata.com/products/hong-kong-to-los-angeles-2015-to-2024)说明它提供每周、即期加合约加包舱协议的综合成交数据，限内部使用，再发表须书面许可；它是具体机场对，售卖年份跨三年以上，产品页不证明本项目手里有逐周记录。[Drewry 月度 Airfreight Insight](https://www.drewry.co.uk/maritime-research-products/airfreight-insight-annual-subscription?redirected=1)提供多条机场对机场基准；[公开指数](https://www.drewry.co.uk/supply-chain-advisors/supply-chain-expertise/airfreight-index)是 44 条东西向航线、1,000 kg 以上货物的加权价格。机场对覆盖和使用权需按交付品核对。[香港机场 Cargo Intelligent Portal](https://www.hkiacargo.com/en/market-insights)的公开入口提供月度货运统计，能给货量研究找资料，本轮未取得可代替上述运价的价格历史。

**取数后的最低验收。** 对 BAI 应在实际授权范围内分别核行：可内部加工、可估计模型、可对外展示哪些派生结果、原始值能否再分发。[Baltic 数据政策](https://www.balticexchange.com/en/site-services/data-policy.html)按订阅类型规定权利；[非展示用途说明](https://www.balticexchange.com/en/data-services/Non-Display.html)对通过供应商获取的数据及派生使用另有说明。逐期记录观察周、发布时间或安全滞后依据、单位与修订版本；缺周按原有日历保留。复现包可以包含代码、数据定义与允许展示的结果。现有权限下不复制商业历史或用价格截图片段拼成训练集。
