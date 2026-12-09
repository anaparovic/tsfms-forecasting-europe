# Pipeline documentation

| # | Step | Doc | Script |
|---|---|---|---|
| 1 | Download and build the weekly data | [01_data.md](01_data.md) | `code/data_import.py` |
| 2 | Run the models | [02_models.md](02_models.md) | `code/backtest.py` |
| 3 | Retrospective forecasts and plots | [03_backtest.md](03_backtest.md) | `code/backtest.py`, `code/plot_forecasts.py` |
| 4 | Weekly real-time forecasts (GitHub Actions) | [04_weekly.md](04_weekly.md) | `code/run_weekly.py`, `.github/workflows/weekly.yml` |

## Code layout
| File | Role |
|---|---|
| `config.yaml` | all settings: targets, models, versions, seasons, COVID, FluID locations, cleaning, forecast dates |
| `code/tsfm_europe/common.py` | horizons, quantiles, output format, input checks, `load_config` |
| `code/tsfm_europe/download.py` | ERVISS (pyerviss) and WHO downloads |
| `code/tsfm_europe/preprocess.py` | weekly data of all locations and `value_clean` |
| `code/tsfm_europe/data.py` | model input at a forecast date, seasons and forecast dates of the backtest |
| `code/tsfm_europe/weekly.py` | weekly pipeline: forecast date of a run, window, model x version runs |
| `code/tsfm_europe/{chronos,timesfm,tabpfnts}_model.py` | model wrappers (from epi-tsfm) |

## Weekly pipeline
Done: see [04_weekly.md](04_weekly.md) (`code/check_new_data.py`, `code/run_forecasts.py`, `code/weekly_report.py`,
`code/run_weekly.py`, `.github/workflows/weekly.yml`). The data of every week is kept in the git history (the raw
data is committed every week) and is ECDC's snapshot of that date.

## To check
1. Cleaning at the end of the series: the last weeks have no 4 weeks after them, so the spike/dip rule only
   sees the past there (also in the backtest, where every forecast date is cleaned with only the weeks up to
   it). To check.

## Differences from TSFM-ensemble-influcast
The layout follows [TSFM-ensemble-influcast](https://github.com/sfiandrino/TSFM-ensemble-influcast), but the
method is different on purpose:

| | TSFM-ensemble-influcast | this repository |
|---|---|---|
| long gaps (summer) | filled with 0 | itpT: interpolated / itpF: NaN |
| data versions | A = ARI, B = ARI + historical ILI | itpT / itpF; ILI and ARI separately |
| cleaning | interpolation of gaps of at most 2 weeks | + spike/dip rule (4 weeks before and after) |
| location lagging behind | last value carried forward, at most 2 weeks | the same |
| data | snapshot per week (`YYYY_WW`) | ECDC snapshot of each forecast date from 2023-11-24, latest data before; cleaned at every forecast date with only the weeks up to it |
| output | Influcast format | hub format (epi-tsfm) |
| ensemble | median of at least 2 models | none |
