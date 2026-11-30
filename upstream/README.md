# China-origin air import charges per gross kg
The U.S. Census target is the sum of reported air freight, insurance and related charges divided by reported shipping weight. It covers all U.S. entry points and includes transit via third countries. The archived Schott vintage ends in February 2025. The original long-window research and its comparison with the shorter window remain here; do not use their final archived value as a current airport spot rate.

From this directory with Python 3.12:
```sh
python -m pip install -r requirements.txt
python -m research.run --as-of 2026-11-10 --out reproduced-results.json
python -m unittest discover -s tests -p test_research.py
python pipeline/audit_market.py
```
[Source and archive reconstruction](data/MARKET_SOURCES.md) · [Drivers and publication lags](data/FACTORS.md) · [Results](research/REPORT.md) · [Sensitivity to training start](research/SENSITIVITY.md). The direct model uses only NumPy. The optional raw-data downloader needs pandas and curl; refreshing the optional T-100 capacity series uses DuckDB. The main dashboard runs without these packages. China code refers to origin of goods, not flight origin.

The 182 monthly observations span January 2010–February 2025. The 24 one-month-ahead holdout predictions feed the executive purchase scenario in `../decision/`. Keep an independently sourced newer month in a new candidate directory and reconcile the detailed totals to Census control totals before expanding the frozen series.
