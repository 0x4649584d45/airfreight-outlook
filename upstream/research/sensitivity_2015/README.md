# 2015 年起始样本：训练窗敏感性记录

此处保存 2015-01 至 2025-02 的 122 个完整目标月、对应 HS2 面板及以这一训练窗生成的两个完整研究输出。封存目标都是 2023-03 至 2025-02；改变起始年份的比较只改变可见的训练、预选和区间校准历史，模型、特征和评价口径相同。原始阶段使用的市场及因子文件、JSON 输出哈希见 SHA256.csv。

从项目根目录重建本目录，其他输入沿用 data/ 中对应公开特征：

```powershell
python -m research.run --as-of 2026-11-10 --market research/sensitivity_2015/market.csv --hs2 research/sensitivity_2015/hs2.csv --out research/sensitivity_2015/results.json
python -m research.bridge --as-of 2026-11-10 --market research/sensitivity_2015/market.csv --out research/sensitivity_2015/bridge.json
```
