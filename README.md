# Airfreight Outlook

**[Try the calculator](https://0x4649584d45.github.io/airfreight/)** · [December checks](docs/observations.md) · [中文说明](README.zh-CN.md) · [Data rights](NOTICES.md)

[![A ten-tonne booking costs CNY 10,000 more at a lock of 41 than a wait assumption of 40.](docs/previews/lock-or-wait.jpg)](https://0x4649584d45.github.io/airfreight/)

I redirected the prototype from shipment quoting to the manager’s capacity decision and required comparable prices with publication dates. Codex implemented the research, models and software. On 7 and 14 December, neither qualifying price had arrived by the time of the check, before 10:00 in Shanghai.

**Should a freight forwarder commit capacity now or wait for a better rate?** A decision depends on how far a price might move, the cost of being wrong, and whether the number measures what the forwarder will actually buy. This local research application answers those questions separately for each market. It does not require carrier contracts or customer records.

| Market and decision | What the research supports, as of 30 November 2026 |
|---|---|
| **Shanghai Pudong → Los Angeles: lock two weeks ahead?** | **No defensible market point forecast yet.** Of 78 elapsed departure weeks examined, none has a verifiable price for the same 500 kg+ direct product, buyer, fee scope and publication cutoff. Use two comparable assumptions instead: for 10,000 chargeable kg, locking at CNY 41/kg versus waiting at CNY 40/kg costs CNY 10,000 extra if the assumed spot rate materialises. [Data qualification](route_search/shanghai_experiment/README.md) |
| **Hong Kong → United States: December yield** | **USD 7.36 per chargeable kg**, up USD 0.21 (+2.94%) versus the published October yield of 7.15. The rule projects half the last monthly increase; it is a dated, unscored hypothesis. There is insufficient licensed history to estimate a typical error for this lane. [Frozen estimate and benchmark](magnitude/result.json) |
| **Santiago → Miami: does the method work with a longer public series?** | December's estimate was **USD 1.8819 per gross kg**, down 6.27% from September. In 12 historical decisions the three-observation mean had a mean absolute error (MAE) of **0.2205**, versus **0.2896** for carrying forward the latest value. Those months informed model choice. The forecast fall of 0.1259 was smaller than the historical MAE. This is a Chilean customs DDP freight-cost cohort, not a substitute for the China lane. [Prices, cutoffs and errors](route_search/chile_model/README.md) |

**Run the dashboard.** Download this repository and unzip it. With Python 3.10+ installed, run the command from the unzipped directory. Windows users can also double-click [Start-Outlook.cmd](Start-Outlook.cmd).

```sh
python app/server.py --open
```

The server listens on your own computer. The Chinese-language dashboard shows dated China and Hong Kong outlooks, a local Shanghai lock-cost calculator and a 24-month procurement replay with different volume and risk assumptions. In the calculator, your inputs stay in your browser and clear on refresh. For an English, server-free example, open [the executive brief](docs/index.html) in your browser.

**Reproduce the analysis.** The app, tests and principal route models use the Python standard library. Replay the frozen research, then optionally include the original Census forecasting study:

```sh
python verify.py
# Optional: in a project environment with Python 3.12:
python -m pip install -r upstream/requirements.txt
python verify.py --upstream
```

| Research question | Evidence |
|---|---|
| What exactly was forecast, and when can it be scored? | [China direction record](outlook/2026-11-10.json), [Hong Kong rule and failure case](docs/HKG_CASE.md), [Chile dated forecast](route_search/chile_model/frozen_2026-11-30/forecast.json), [Shanghai W+2 protocol](route_search/shanghai_experiment/PROTOCOL.md). |
| What does the original China study measure? | [182 months of U.S. import charges per gross kg](upstream/README.md), with walk-forward simple rules, ridge models, feature ablations and sensitivity to training-window length. The Schott archive stops at February 2025; it underpins a historical [24-month decision experiment](decision/README.md), not a current lane quote. |
| What did not beat the baseline? | On the Asian inbound BLS price index, a momentum direction rule scored **8/23** versus **11/23** for a historical-majority baseline. [Definitions and confusion matrices](experiment/README.md) · [Regional magnitude comparison](regional/README.md). |
| How can the evidence be refreshed? | [Chile archive aggregation and dated scoring](route_search/chile_history/README.md), [Shanghai eligibility and registration](route_search/shanghai_experiment/README.md), [fuel and calendar vintages](route_search/shanghai_factors/README.md), [China target update adapter](upstream/data/MARKET_SOURCES.md). New observations, revisions and forecast receipts are kept separate. |
| Which prior research informed the choices? | [Route-specific fuel lags, time-ordered benchmarks and procurement decisions](docs/RESEARCH.md). |

The project owner set the commercial question, challenged stale data and directional-only forecasts, and requested separate tests for Shanghai and Chile. Software implementation, data preparation and test automation were developed with AI assistance. The [MIT License](LICENSE) covers project software; external data retain their own terms.

[Verification record](docs/VERIFICATION.md) · [Full dashboard preview](docs/previews/lock-card-desktop.png)
