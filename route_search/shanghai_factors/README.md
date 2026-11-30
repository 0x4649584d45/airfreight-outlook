# 提前两周决策时，哪些外部因素已经可见

[factors.csv](factors.csv) 是周实验的实际输入。每行有指标、所属周一、该版可用时间、数值、来源、原件摘要和使用依据。2026-11-30 周一 10:00 判断 12-14 至 12-20 出运时，能确定中国已公告节假日为 **0 天**；归档航煤周价已过期，没有输入本周模型。两类数据都不提供上海买价。

**航空煤油。** 来源是美国 EIA 经圣路易斯联储 [ALFRED 归档的 WJFUELUSGULF](https://alfred.stlouisfed.org/series?seid=WJFUELUSGULF)，美国墨西哥湾煤油型航空燃油周均现货价，美元/美制加仑。它是外部成本代理，不是浦东航油价或航司燃油附加费。[FRED 的该序列](https://fred.stlouisfed.org/series/WJFUELUSGULF)标记为 *Public Domain: Citation Requested*。来源署名：U.S. Energy Information Administration, Spot Prices；Archival Federal Reserve Economic Data, Federal Reserve Bank of St. Louis，2026-11-30 取样。

在[真实版本下载表单](https://alfred.stlouisfed.org/series/downloaddata?seid=WJFUELUSGULF)选择原单位、观察期 2024-01-01 至 2026-09-04、这一范围至 2026-11-30 的全部版本日期、格式 **Observations by Real-Time Period / Zipped CSV**。下载的[原始 CSV](alfred_wjfuelusgulf.csv)中有 140 个观测周、149 个版本行，144 个正价格版本。零与空值不当作燃油报价。例如截至 2024-05-31 的价格先后公布为 2.349、1.762、2.349、2.335；回测只用决策当日已可见的版本。观察日是截至周五，CSV 中的 `realtime_start_date` 才是该版可追溯的日期；统一取该日 23:59:59 UTC−6，夏令时额外滞后一小时。没有新周价时不拿历史终值续填。原始 CSV 的 SHA-256 为 `120b65b22463b4161c1503995e0ddfe08ccced69875f3ee44aa65024fe971ce6`。本次取到的最新周截至 9 月 4 日，版本日为 9 月 10 日；这并非关于其他来源是否继续报价的结论。

**节假日。** [国务院通知所列区间与原件摘要](holidays.json)覆盖 2024–2027 年。计算每个完整自然周落入通知所列放假及连休区间的日数（0–7）；普通周末不计，补班日在放假区间之外。208 个目标周包括已公布日历中的未来周，不是 208 个历史价格样本。跨年周须两年的日历都已公开，取两者中较晚的发布时间；表中给出较晚原件的链接，另一原件可由年份在 JSON 中找到。边界周有任一天缺日历则不生成。该指标不是机场关闭日或美国节假日。官方原文：[2024](https://jdjc.mof.gov.cn/fgzd/202310/t20231025_3913088.htm) · [2025](https://www.gov.cn/zhengce/zhengceku/202411/content_6986383.htm) · [2026](https://www.gov.cn/zhengce/zhengceku/202511/content_7047091.htm) · [2027](https://www.gov.cn/zhengce/content/202611/content_7085101.htm)。

**复算与更新。** 在本目录运行 `python build.py --output reproduced.csv`。要刷新燃油，从上面表单重新选择所需版本日期，保留新版原始 CSV，执行 `python build.py --fuel 新版原始.csv --output 新版因素.csv`；再用实验的 `--factors` 指向新文件。历史已冻结输入保持不变。如正价格被官方撤回，构建停止，须先处理该缺报版本再继续。运力只有取得直飞班次和时点证据后才另行纳入。
