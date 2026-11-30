# 圣地亚哥机场出境、迈阿密卸货：延长历史的方法

使用智利国家海关（Servicio Nacional de Aduanas）的出口申报 DUS。每月只保留空运、圣地亚哥机场装运、迈阿密卸货、美国为目的国、DDP 条款、美元计价且运费和毛重均为正的申报单。把整单去重后求**国际运输费总和 ÷ 毛重总和**，单位 USD/毛重公斤；保险另列，不计入。运费可涵盖至约定交付地的运输；不同月份货物构成会变。[字段、代码、官方填表依据](../chile/README.md)

[2019-01 至 2026-09 月表](monthly.csv)共 **93 个连续月份**。311,544 份该走廊申报中，**13,614 份**符合条款及金额条件。每行附运费、毛重、单数、最大一票占比、原档 URL、原档 SHA-256、门户创建和最后修改时间。月份结束至该版可用相隔 19–38 天，中位数 29 天。回放使用创建与修改两个时间较晚者，且须严格早于决策日。门户标的是所取档案这一版的日期，不是完整的历次修订台账。本次月表 SHA-256：`e4b9d0c520d9eecd166402619b798981f6f69bc78122e5b9cb6e5698dd556fa5`。

**数据出处。** 2019–2023 年官方目录分别为 [2019](https://datos.gob.cl/api/3/action/package_show?id=registro-de-exportacion-2019)、[2020](https://datos.gob.cl/api/3/action/package_show?id=registro-de-exportacion-2020)、[2021](https://datos.gob.cl/api/3/action/package_show?id=registro-de-exportacion-2021)、[2022](https://datos.gob.cl/api/3/action/package_show?id=registro-de-exportacion-2022)、[2023](https://datos.gob.cl/api/3/action/package_show?id=registro-de-exportacion-2023)。本目录保留各年官方目录的资源名、地址、版本日期、大小，以及用于该聚合的字段列号。[2024–2026 年来源及字典](../chile/README.md)沿用原研究。数据按 [Open Data Commons Attribution License](https://opendatacommons.org/licenses/by/1-0/) 开放。本项目提供汇总和研究代码，不随包分发任何单票。

**复算。** 从 `route_search` 目录运行，使用 Python 3、curl 和 UnRAR。以下例子把原档存入本机临时目录。下载中断可重跑以复用成功的文件。

```powershell
$cache = Join-Path ([IO.Path]::GetTempPath()) 'chile-dus-rates'
python chile_history/fetch.py $cache
python chile/get_months.py chile/catalog-2024.json $cache 2024
python chile/get_months.py chile/catalog-2025.json $cache 2025
python chile/get_months.py chile/catalog-2026.json $cache 2026
python chile_history/build.py $cache --unrar "C:/Program Files/WinRAR/UnRAR.exe"
```

`build.py` 逐年按该年字典定位字段，按档案时序去重，保留每个原档的摘要。写表前逐字段核对 2024-01 至 2026-09 的 33 个同月份与[原研究月表](../chile/monthly.csv)一致；新增月份保留。独立抽验的 2019 年 1 月，3,041 份该走廊申报中有 372 份合格：1,642,083.80 美元除以 1,211,025.53 毛重公斤，得到 1.355945 美元/公斤。

**12 月实值公布后的评分。** 在 `route_search` 目录执行。先按上面的步骤备好完整原档缓存；以下命令将旧年份缓存复制到独立目录，重新下载官方最新 2026 年目录及该年各月原档，避免复用同名但可能已修订的档案。原月表和 [11 月 30 日冻结的预测](../chile_model/frozen_2026-11-30/forecast.json)留在原处。

```powershell
$cache = Join-Path ([IO.Path]::GetTempPath()) 'chile-dus-rates'
$checked = Get-Date -Format 'yyyy-MM-dd'
$run = Join-Path ([IO.Path]::GetTempPath()) ('chile-score-' + [guid]::NewGuid().ToString('N'))
$raw = New-Item -ItemType Directory -Path (Join-Path $run 'raw') -Force
Get-ChildItem -LiteralPath $cache -File | Where-Object { $_.Name -match '^20(19|2[0-5])-\d{2}\.(rar|zip)$' } | Copy-Item -Destination $raw.FullName
$catalog = Join-Path $run 'catalog-2026.json'
$table = Join-Path $run 'monthly.csv'
$receipt = Join-Path $run 'december-score.json'
curl.exe -fsSL --retry 2 'https://datos.gob.cl/api/3/action/package_show?id=registro-de-exportacion-2026' -o $catalog
if ($LASTEXITCODE) { throw '未下载到官方目录' }
python chile/get_months.py $catalog $raw.FullName 2026
if ($LASTEXITCODE) { throw '2026 月档下载未完成' }
python chile_history/build.py $raw.FullName --catalog-2026 $catalog --output $table --unrar 'C:/Program Files/WinRAR/UnRAR.exe'
if ($LASTEXITCODE) { throw '历史月表未通过校验；请检查构建错误' }
python chile_model/score.py chile_model/frozen_2026-11-30/forecast.json $table --checked-on $checked --receipt $receipt
if ($LASTEXITCODE) { throw '未能写入评分回执' }
Write-Output $run
```

在 2026-11-30 之后运行。12 月档缺失或其可用日不早于评分日时，回执标记 `pending`；之后用真实检查日期再次执行。标为 `scored` 时，回执包含 12 月实值、实际相对 9 月的变化、各模型的误差、目标原档与冻结预测的 SHA-256。若构建报告某个冻结月份缺失或字段不同（包括时间、原档摘要），本次不写月表：保留两版目录和原档核对差异，单独记录修订，不替换原预测或原月表。
