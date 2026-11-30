# 圣地亚哥机场始发、迈阿密卸货：空运申报运费历史

[monthly.csv](monthly.csv) 是可按发布时间回放的历史数据。范围为 **2024 年 1 月至 2026 年 9 月，连续 33 个月**，来源为智利海关（Servicio Nacional de Aduanas）的出口申报 DUS。每月有 57–175 份符合条件的整单，共 3,873 份。这条线路在南美与美国之间，适合检验幅度预测的方法；不代表中美或亚太市场。

**预测标的。** 智利圣地亚哥 Arturo Merino Benítez 机场起运，航空出境，迈阿密卸货、美国为目的国；货物买卖条款固定为 DDP、买卖币种固定为美元。每期取入选整单申报的国际运输费总和，除以这些整单的毛重总和。单位 USD/毛重公斤。海关把运费、保险分列；这里只取运费。申报运费可能覆盖从起运点到约定目的点的运输，不是 DDP 全包价，也不是按计费重计算的货代机场到机场即期买价。[DUS 官方填表规则：地区与运输、币种、包装重量、运费和保险](https://www.bcn.cl/leychile/navegar?i=1002774)

**实际规模。** 33 份月档共有 175,508 条符合路线条件的品项记录，对应 115,169 份整单。固定 DDP、美元、正运费、正毛重后保留 3,873 份（约 3.36%）。固定条款是为了不把不同费用范围混成走势；样本代表这一批出口货物，不是全航线指数。每月货类、单票规模仍会变化，所以文件另列最大一票的运费和重量占比。2026 年 6 月最大一票占当月样本运费的 14.50%。

| 核验例 | 入选整单 | 运输费（USD） | 毛重（kg） | USD/毛重 kg | 当前文件可用日 |
|---|---:|---:|---:|---:|---|
| 2026-06 | 118 | 298,078.94 | 114,328.78 | 2.607208 | 2026-07-30 |
| 2026-09 | 97 | 144,057.95 | 71,748.00 | 2.007832 | 2026-10-30 |

这两期已分别使用另一套 SQLite 按整单去重、求和的计算方法复核。33 个月内未出现入选单的申报接受月与档案月份不同，也没有跨期重复或同单不同运费/重量的情况。`reference_month` 表示海关按月归档的申报，不是航班起飞月。官网 2026 年目录核验时最后一份是 9 月档。

**可获时间。** 每行保留 CKAN 资源级的创建时间和最后修改时间，`conservative_known_on` 取二者较晚的**日期**；原字段没有时区。回放应只用可用日**严格早于**决策日的行。2024 年 8 月档于 10 月 5 日创建、10 月 8 日修改，目前下载的文件应到 10 月 8 日才算可用。这里能追溯的是档案门户的版本时点，不是每张航空运单的首发或逐次修订历史。[2024 年目录](https://datos.gob.cl/api/3/action/package_show?id=registro-de-exportaciones-2024) · [2025 年目录](https://datos.gob.cl/api/3/action/package_show?id=registro-de-exportaciones-2025) · [2026 年目录](https://datos.gob.cl/api/3/action/package_show?id=registro-de-exportacion-2026)

**复算规则。** 字段顺序由每年官方数据字典 XLSX 的 `titulos` 页读取，筛选 `PUERTOEMB=992`、`VIATRANSPORTE=4`、`PUERTODESEMB=141`、`PAISDESTINO=225`，并核对三项地名；`MONEDA=13` 指美元交易，`CLAUSULAVENTA=9` 指 DDP。`VALORFLETE` 和 `PESOBRUTOTOTAL` 都是整单值，按 `FECHAACEPT, NUMEROIDENT, ADUANA, TIPOOPERACION` 去重后才汇总。跨月遇重复整单，仅保留首次出现；同月同键有不同金额、毛重、币种或条款则剔除。文件中的 42 行短记录按已能读取的路线字段判定均不属于本线路。完整逻辑见 [build_monthly.py](build_monthly.py)。[海关交易条款表的官方修订公告](https://www.bcn.cl/leychile/navegar?idNorma=1150846)；[使用该表的出口电子发票字段代码对照](https://facto.cl/es-cl/documentacion/api/ejemplos/tabla-de-codigos/)。

**重建。** 在本目录运行以下命令。需要 Python 3、`curl` 和可解 RAR 的 `unrar`。月档不需要登录或密钥；聚合结果不保留任何单票、企业标识或个人信息。

```powershell
python get_months.py catalog-2024.json cache 2024
python get_months.py catalog-2025.json cache 2025
python get_months.py catalog-2026.json cache 2026
python build_monthly.py cache --unrar "C:/Program Files/WinRAR/UnRAR.exe"
```

CSV 逐月记录下载链接与原始文件 SHA-256；目录资源与三个年度的字段列号随结果保存；原始数据字典可由官方目录核对。每年目录均标明 [Open Data Commons Attribution License](https://opendatacommons.org/licenses/by/1-0/)。来源署名：Servicio Nacional de Aduanas de Chile，智利政府开放数据门户，Registro de Exportaciones 2024、2025、2026。本项目提供筛选、去重与汇总结果。
