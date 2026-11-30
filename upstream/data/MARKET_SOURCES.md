# 中国原产货物空运入美的月度运保杂费

**主发布窗口为 2010-01 至 2025-02，共 182 个连续月。** 47,958,083 条中国原产明细汇总为 17,836 个“月 × HS 章”记录；182 个原始文件合计 11.17 GB。用于检验训练起点敏感性的原窗口为 2015-01 至 2025-02，共 122 个月，研究归档在 `research/sensitivity_2015/`。两次提取的 122 个重叠月，其市场表、HS2 明细和原始来源回执逐字节一致。`snapshot_windows.json` 记录两个窗口各自的行数、来源文件字节数和输出哈希。

`market.csv` 按美国进口统计月列出空运进口费用总额（美元）、运输毛重（公斤）和两者之比。`hs2.csv` 保留同一范围在 HS 两位章的费用和重量，含特别分类章。章代码是两位文本（如 `01`）。每月各章的分子、分母分别相加得到全国数；应先加总再相除。运输毛重含货物自身和通常的裹包、纸箱、木箱等包装；大型外部运输容器不计入。国际货运代理报价通常按计费重结算，与这里的毛重分母不同。

| 输出列 | 定义及计算 |
|---|---|
| `month` | `year` 与 `month` 合成的 YYYY-MM；全国表每月唯一。 |
| `hs2` | HTS 商品代码左补零至十位后取前两位；分章表按月份和章唯一。 |
| `air_charges_usd` | 筛选原产国后，按月份或月份 × HS2 累加 `air_cha_mo`，名义美元。 |
| `air_weight_kg` | 按相同条件累加 `air_wgt_mo`，公斤。 |
| `cost_usd_kg` | 全国月费用 / 全国月毛重，以 USD/kg 保留十位小数。分项金额和重量保留源文件中的整数。 |

**原始统计与定义。** 美国 Census [商品贸易进口数据产品](https://www.census.gov/foreign-trade/data/IMDB.html)和[定宽记录布局](https://www.census.gov/foreign-trade/reference/products/layouts/imdb.html)定义了进口细表 `IMP_DETL` 的两个月度字段 `AIR_CHA_MO`、`AIR_WGT_MO`。按 [Census Schedule C](https://www.census.gov/foreign-trade/schedules/c/countrycodes.html) 筛选 5700（中国）；香港为 5820，澳门为 5660。以货物进入美国时的运输方式为准，可能经第三地转运，涵盖全美入境口岸。统计月是美国海关放行月份。[统计方法](https://www.census.gov/foreign-trade/guide/sec2.html)界定进口费用为从出口国出口口岸运输工具旁至美国第一入境口岸运输工具旁的运费、保险和其他费用，排除美国进口关税。该指标随申报货物组合变化。

**本次归档来源。** Peter K. Schott 在[研究数据目录](https://sompks4.github.io/sub_data.html)公开由美国 Census 原档转换的 Stata 文件，注明购自 Census、由 Yale Social Sciences Library 资助。使用数据时请同时引用 Schott, P. K. (2008), [The relative sophistication of Chinese exports](https://doi.org/10.1111/j.1468-0327.2007.00195.x)。本项目于 2026-11-10 读取作者网页及数据；目录的版本标注为 v2025.4.21。1–11 月从 Monthly Files 的 ZIP 中读一个 .dta；12 月在 Annual Files 内，是独立 .dta 文件。两处均取单月 `_mo` 字段。作者镜像实测到 2025-02；期间使用的每个文件的稳定分享链接、字节数、SHA-256 及匹配中国的贸易细表行数见 `schott_manifest.csv`。“细表行数”是贸易统计汇总记录数，包含当月运输量为零的记录，与运单数量不同。项目分发聚合结果；复现脚本从研究者的原始发布点读取明细。

**可用时点。** Census 表示[通常在参考月结束后约 35 天](https://www.census.gov/econ/overview/mt0100.html)发布；历史归档保存的版本与每个预测日首次发布版本可能不同。预测回放中对数据可用性的具体截断见研究协议。最近统计月、实际取数日以及模型决策日是三个不同日期；2025-02 以后若仍使用本冻结快照，输出属于历史情景。

**独立检查。** 2024-01 的整张作者原表另以非分块方式筛选，费用与毛重先按行转为整数再求和，得到 254,702,370 美元 / 70,195,900 kg = 3.628450807 美元/kg；全国与 98 章中的各项加总均使用整数。Schott 原表的金额、重量列为单精度浮点型的样本直接求和会因累加顺序损失几个单位；转为整数可以避免这类累加误差，原表自身存储精度仍受其数据类型限制。

[Kim Ruhl 的独立 Census 月度整理](https://github.com/ruhl0029/us-import-data)存有 HS10 × 原产国记录，文件清单截至 2021-05；抽查的 CSV 包含 AIR_WGT_MO 及 AIR_VAL_MO，未列 AIR_CHA_MO，因此用于核对毛重。2019-01（94,483,129 kg）及 2020-06（123,515,052 kg）两份整理完全相符。2015-12 分别为 Schott 100,348,715 kg、Ruhl 100,397,898 kg，相差 49,183 kg，约为 Ruhl 读数的 0.049%。两者各自的原始版本/收集过程不同，差值原因未被单独证实；冻结序列统一使用 Schott 原表。三份核验 CSV 的下载哈希见 `market_crosscheck.csv`。

**在项目根目录复算历史。** 已运行的解析环境为 Python 3.12.14、pandas 3.0.1、NumPy 2.3.5 和 curl 8.21.0；仅采集器需要 pandas。若使用单独的项目环境，在 PowerShell 中运行：

```powershell
uv venv .cache/data-venv --python 3.12
uv pip install --python .cache/data-venv/Scripts/python.exe pandas==3.0.1 numpy==2.3.5
./.cache/data-venv/Scripts/python.exe pipeline/acquire_schott.py --start 2010-01 --end 2025-02 --workers 3
```

采集器逐月验证参考年月、国家代码、数值整数性和 HS10 章映射；缓存在 `.cache/schott`，完成月份可复用。12 月原始文件较大，支持续传。所有请求月份通过后再导出 CSV，默认单机离线浏览使用已经交付的聚合文件。

复算先前的 122 月冻结窗口时，改用 `--start 2015-01 --end 2025-02 --output runtime/rebuilt-2015`。采集器检查已发布源文件哈希；新结果若会截短现有文件或发生源文件修订，需另选输出目录再比较。窗口的行数、来源文件总字节数与 SHA-256 保存在 `snapshot_windows.json`。

运行 `python pipeline/audit_market.py` 可检查月份连续性、回执完整性、HS 章唯一性，并核对每月逐章加总和小数比值；控制台同时给出输出文件 SHA-256。

**从官方 ZIP 建立候选更新。** 官方开放了免密钥的[当期月份入口](https://www.census.gov/foreign-trade/data/dataproducts.html)。在网络可达时用下面的命令；已有官网文件时，可在同一命令后添加 `--local-zips "path/to/zips"`，文件名例如 `IMDB2503.ZIP`。更新器只需要 Python 3.11+ 标准库与 curl。

```powershell
python pipeline/refresh_census.py --start 2025-03 --end 2025-05
```

更新器从 `IMP_CTY.TXT` 读取国家控制总计、再从 `IMP_DETL.TXT` 汇总原产国及 HS 章；费用与毛重必须分别对账。它还检查月份连续性，整批通过后才创建新的 `runtime/census-2025-03-2025-05` 目录。现有 CSV、模型和研究结果保留原版本。将已核验候选升级为新版时，应同步刷新外部变量并重跑研究、数据库与界面验收。相同期存在两个来源时，候选目录的 `census_manifest.csv` 指明采用官方更新的月份。
