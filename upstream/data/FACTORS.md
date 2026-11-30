# 外部因素与数据时间

|因子|发布者与提取方式|单位及覆盖|
|---|---|---|
|航空煤油|[EIA 月均原表](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=EER_EPJK_PF4_RGC_DPG&f=M)，2026-11-04 版|2010-01 至 2026-10，美国湾岸 FOB 美元/美制加仑。不是中国机场实际采购价。|
|亚洲入境运价|[BLS EIUIC1312](https://download.bls.gov/pub/time.series/ei/)；早期记录取 [DBnomics BLS 镜像](https://api.db.nomics.world/v22/series/BLS/ei/EIUIC1312?observations=1)，新记录从 [BLS 历史新闻稿](https://www.bls.gov/bls/news-release/ximpim.htm) 中的 Inbound Air Freight → Asia 行取数|2000=100。external.csv 的镜像截至 2025-01；bls_releases.csv 独立补充至 2026-09 并保存每条记录公开日期。2025-10 政府拨款中断，原发布缺失。2025-12 使用 2026-03-05 版的上月列，因此保留 3 月 5 日作为该版本可用日。|
|汇率|[ECB 欧元参考汇率](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html)，经 [Frankfurter](https://frankfurter.dev/) 读取 USD→CNY 交叉汇率|2010-01 至 2026-10，人民币/美元，取公布交易日的月均。|
|直飞供给|[美国交通部 T-100 航段说明](https://www.transportation.gov/policy/aviation-policy/us-international-air-passenger-and-freight-statistics-report)；由 [Unison Consulting 转存的 T-100 年度 Parquet](https://github.com/Unison-Consulting-Inc/AirportData/tree/52aa3d888dabe6a38e799064dc28627bc0d68f92/t100_seg) 汇总，文件 SHA-256 见 capacity_manifest.csv|2010-01 至 2026-07，共 199 月。ORIGIN_COUNTRY=CN、DEST_COUNTRY=US；以始发/到达国家区分直飞航段。货机载荷仅含 AIRCRAFT_CONFIG=2；运输吨位含所有配置，原始磅乘 0.45359237 转公斤。客机座位不直接折算货重。|
|移动春节|[香港天文台逐年公农历对照](https://www.hko.gov.hk/en/gts/time/conversion1_text.htm)，2010 另附官方除夕通告|逐年历日可提前确定；春节备货窗口是研究假设，和承运人的实际放假日期分别处理。|
|贸易发布时点|[Census/BEA FT900 历史稿](https://www.census.gov/foreign-trade/Press-Release/ft900_index.html)；trade_calendar.csv 每行指向原始发布日期证据|含最后 24 个封存目标月及 2018–19 延迟发布期；其余未查到日期的月份使用保守的发布滞后假设。首次公布日不等于拿到了经历史版本核验的初值。|

**容量读数示例。** 2026 年 7 月，该表记录中国大陆至美国 1,481 个直飞航段班次，其中 1,046 个为全货机班次；全货机可用载荷约 1.164 亿公斤。实际航空进口统计可包括经香港或第三地的中国原产货物，因此不能拿全国进口毛重直接除这个载荷当作航线载运率。

**复现：** `python scripts/capacity.py` 从已固定的源版本提取；`python scripts/sync_external.py --through 2026-10 --refresh-jet` 刷新燃油、汇率及长期 BLS 数据。BLS 新发布表与 HKO 日历保留逐行出处，可直接核对。政策、港口和企业案例的用途在 docs/CASES.md 中说明。
