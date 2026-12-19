# Airfreight Outlook

A freight forwarder can book cargo space early or wait for the spot rate. The [calculator](https://0x4649584d45.github.io/airfreight/) compares both costs for the same shipment. [中文说明](README.zh-CN.md)

[![Comparing two booking prices for a ten-tonne shipment](docs/previews/lock-or-wait.jpg)](https://0x4649584d45.github.io/airfreight/)

I asked for prices a buyer could verify at the time of booking. For Shanghai to Los Angeles the two [December checks](docs/observations.md) still found no comparable quotes before 10:00 in Shanghai. You can enter your own estimates in the calculator. The [source notes](NOTICES.md) explain the coverage and data rights.

| Market and decision | What the research supports, as of 30 November 2026 |
|---|---|
| **Shanghai Pudong to Los Angeles, two weeks before departure** | **No defensible market point forecast yet.** Of 78 elapsed departure weeks examined, none has a verifiable price for the same 500 kg+ direct product, buyer, fee scope and publication cutoff. Use two comparable assumptions instead: for 10,000 chargeable kg, locking at CNY 41/kg versus waiting at CNY 40/kg costs CNY 10,000 extra if the assumed spot rate materialises. [Data qualification](route_search/shanghai_experiment/README.md) |
| **Hong Kong to the United States, December yield** | **USD 7.36 per chargeable kg**, up USD 0.21 (+2.94%) versus the published October yield of 7.15. The rule projects half the last monthly increase; it is a dated, unscored hypothesis. There is insufficient licensed history to estimate a typical error for this lane. [Frozen estimate and benchmark](magnitude/result.json) |
| **Santiago to Miami, historical forecast errors** | December's estimate was **USD 1.8819 per gross kg**, down 6.27% from September. In 12 historical decisions the three-observation mean had a mean absolute error (MAE) of **0.2205**, versus **0.2896** for carrying forward the latest value. Those months informed model choice. The forecast fall of 0.1259 was smaller than the historical MAE. This is a Chilean customs DDP freight-cost cohort, not a substitute for the China lane. [Prices, cutoffs and errors](route_search/chile_model/README.md) |

**Run the dashboard.** Download this repository and unzip it. With Python 3.10+ installed, run the command from the unzipped directory. Windows users can also double-click [Start-Outlook.cmd](Start-Outlook.cmd).

```sh
python app/server.py --open
```

The server listens on your own computer. The Chinese-language dashboard shows dated China and Hong Kong outlooks, a local Shanghai lock-cost calculator and a 24-month procurement replay with different volume and risk assumptions. In the calculator, your inputs stay in your browser and clear on refresh. For an English, server-free example, open [the calculator](docs/index.html) in your browser.

**Reproduce the analysis.** The app, tests and principal route models use the Python standard library. Replay the frozen research, then optionally include the original Census forecasting study:

```sh
python verify.py
# Optional: in a project environment with Python 3.12:
python -m pip install -r upstream/requirements.txt
python verify.py --upstream
```

| Study | Evidence |
|---|---|
| Dated forecasts and scoring rules | [China direction record](outlook/2026-11-10.json), [Hong Kong rule and failure case](docs/HKG_CASE.md), [Chile dated forecast](route_search/chile_model/frozen_2026-11-30/forecast.json), [Shanghai W+2 protocol](route_search/shanghai_experiment/PROTOCOL.md). |
| China study | [182 months of U.S. import charges per gross kg](upstream/README.md), with walk-forward simple rules, ridge models, feature ablations and sensitivity to training-window length. The Schott archive stops at February 2025; it underpins a historical [24-month decision experiment](decision/README.md), not a current lane quote. |
| A failed momentum rule | On the Asian inbound BLS price index, a momentum direction rule scored **8/23** versus **11/23** for a historical-majority baseline. [Definitions and confusion matrices](experiment/README.md), [Regional magnitude comparison](regional/README.md). |
| Data updates | [Chile archive aggregation and dated scoring](route_search/chile_history/README.md), [Shanghai eligibility and registration](route_search/shanghai_experiment/README.md), [fuel and calendar vintages](route_search/shanghai_factors/README.md), [China target update adapter](upstream/data/MARKET_SOURCES.md). New observations, revisions and forecast receipts are kept separate. |
| Prior research | [Route-specific fuel lags, time-ordered benchmarks and procurement decisions](docs/RESEARCH.md). |

I asked for price changes per kilogram and separate tests for Shanghai and Chile. Codex implemented the models, software and automated checks. The [MIT License](LICENSE) covers project software; external data retain their own terms.

[Verification record](docs/VERIFICATION.md), [Full dashboard preview](docs/previews/lock-card-desktop.png)
