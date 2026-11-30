# 香港赴美：预测具体涨跌幅所需的数据

核查日：2026-11-30。研究对象是香港始发、美国目的地、含附加费的市场月度收益，单位为美元/计费公斤。要验证金额误差，需要同一口径的实际值；解释变量可使用其他来源，但必须在出具预测时已经公布。

| 来源 | 本次核实的范围 | 本项目中的用途 |
|---|---|---|
| [WorldACD 月度收益样本](https://www.worldacd.com/trends/yields-rates/) | 官方称公开文件是月度样本，完整城市／国家配对数据提供给订户。[11 月 18 日的 10 月报，第 1 页](https://www.worldacd.com/wp-content/uploads/2026/11/WorldACD-Air-Cargo-Market-Data-Oct26.pdf)明确标出香港→美国 9 月 6.73、10 月 7.15。图上 14 个月的线不等于 14 条标数记录。项目已有 2025 年末至 2026 年初的[独立历史反例](HKG_CASE.md)。 | 可按原件复查这些已引用的单项事实。截至核查日，本项目没有连续数年的该航线授权训练档案，也没有确认 2024–2026 年各月首发版本均齐全。8 月及其他未核定的初值不可从图线估读或按邻月数值反推。 |
| [WorldACD 官网条款](https://www.worldacd.com/terms-conditions/) | 2024-08-22 版本。第 3.1 节保留内容及数据的使用权，写明事先书面许可及法定引用等例外；第 6 节明确限制网站相关的系统性或自动化数据收集。 | 指向原月报、讨论一条已引述的观测，与逐月重建训练数据库是不同用途。后者应以授权交付的数据文件及约定的派生结果用途为基础。 |
| [Baltic 周运价目录](https://www.balticexchange.com/en/data-services/market-information0/air-freight-services.html)；[TAC 历史数据说明](https://airfreightdata.com/pages/faq) | BAI34 是香港→美国的周度一般货物费率；BAI84 是上海浦东→美国。TAC 历史产品以货代交易为主，覆盖即期、合约和包舱；[香港→洛杉矶 2015–2024 产品](https://airfreightdata.com/products/hong-kong-to-los-angeles-2015-to-2024)是机场对。TAC 说明对外展示另须同意。 | 如果经营问题是**两周采购价**而非月度收益，这是优先询证的对象。先核对产品包含哪一条线和近期更新、周度发布时间、内部建模及可公开的派生结果，再独立评估其误差。 |
| [Freightos 大中华→北美航线页](https://www.freightos.com/enterprise/terminal/fax-greater-china-asia-to-north-america/)；[使用条款](https://www.freightos.com/freightos-data-terms-conditions/) | 始发包含香港、上海等，目的地为北美；FAX 是即期指标。一般用途、历史数据、派生用途等按具体订单条款区分。 | 适合核对区域即期市场的背景。当目标是香港→美国含费月收益时，直接将 FAX 作标签会把地区、产品与频率都换掉。 |
| [美国 BLS 11 月 17 日发布档案，表 10](https://www.bls.gov/news.release/archives/ximpim_11172026.htm)；[编制方法](https://www.bls.gov/mxp/publications/additional-publications/air-freight-facts.htm) | Inbound Air Freight 下的 Asia 是亚洲至美国的价格指数。10 月首次公布为 **214.7 指数点**；该期采用的 9 月修订值是 **203.3**，官方环比 **+5.6%**。这是指数点，不是美元/公斤。 | 可作为有发布日期的区域背景；首次公布值与后来修订应分别存放。既有预测使用的是当时可见的数据。 |
| [美国 BTS：T-100 International Segment（所有航司）](https://transtats.bts.gov/TableInfo.asp?gnoyr_VQ=FJE)；[香港政府空运进出货量统计](https://data.gov.hk/en-data/dataset/hk-censtatd-tablechart-410-92011) | BTS 的机场间不停站航段记录有货运量、可用载荷和实际班次；不含成交单价。香港表列进出空运货量，政府数据集标示按季更新。 | 有足够运价历史后，可按公布时点检验需求与运力信息是否降低误差。BTS 直飞航段不代表经转运抵美的全部香港货量，不把吨位直接换算为收益。 |

**取数的首选。** 若沿用当前香港市场月度问题，先取得 WorldACD 同口径月度档案，至少包含月份、初值、发布时间、修订和单位。若首要问题是临近出运买舱的单位成本，则优先同产品、相同重量档的周度成交价，另建实验。两者都无需客户名称或企业逐票明细。此轮官方和商业入口核查没有发现同时满足“香港→美国、含费月收益、足够长、允许本项目复算及开源展示”的免费完整历史。

**怎样知道新数据值钱。** 在相同预测日期、相同目标月上，与沿用最新已知值比较；同时报告每公斤平均绝对误差、变化率平均绝对误差（百分点）、系统性高估或低估、覆盖的测试期数。时间顺序留出不混用初值和未来修订，季节模型需要足够的历年同季样本。新特征先单独与基准对照，在共同月份上复算误差改善；只有评估样本充分时才把误差分布标为有覆盖依据的预测区间。
