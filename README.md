# TSFM forecasts of ILI and ARI in Europe

Zero-shot 1–8 week forecasts of weekly ILI and ARI incidence for the European countries, made with three
time-series foundation models:
- **Chronos-2**
- **TimesFM 2.5**
- **TabPFN-TS**

The data are ERVISS (EU/EEA) and WHO FluID (Switzerland and the UK regions), from season 2014/15. The models
follow [epi-tsfm](https://github.com/ngozzi/epi-tsfm) (wrappers adapted under the MIT license).

This repository only makes the data and the forecasts. The early warning system (MEM thresholds, onset, peak
and end) lives in [tsfms-master-thesis](https://github.com/anaparovic/tsfms-master-thesis) and reads
`target-data/processed/` and `model-output/` from here.

## Flow
```
ERVISS (pyerviss) + WHO FluID ── 1 ──> target-data/raw/ ──> target-data/processed/{ili,ari}.csv, *_season_info.csv
                                                                     │
                                                    ── 2 ──> model-output/<target>/<Model>_<version>/<origin_date>-<Model>_<version>.csv
                                                                     │
                                                    ── 3 ──> figures/forecasts/
```

| # | Step | Script | Doc |
|---|---|---|---|
| 1 | Download and build the weekly data | `python code/data_import.py` (`--no-download`: only rebuild) | [docs/01_data.md](docs/01_data.md) |
| 1b | ERVISS data as published at each forecast date | `python code/snapshots.py` | [docs/03_backtest.md](docs/03_backtest.md) |
| 2 | Retrospective forecasts of one model | `python code/backtest.py --model Chronos --target ILI` | [docs/02_models.md](docs/02_models.md) |
| 3 | Plots of the forecasts | `python code/plot_forecasts.py --seasons 2017/18 2024/25` | [docs/03_backtest.md](docs/03_backtest.md) |
| 4 | Baseline of the RespiCast hub, then scores (WIS, coverage), as in TSFM-ensemble-influcast | `python code/respicast.py`, `python code/score.py` | [docs/03_backtest.md](docs/03_backtest.md) |

`notebooks/data_exploration.ipynb` describes the raw data, `notebooks/data_preprocessing.ipynb` explains every
step of 1 with tables and before/after figures (set `TARGET = "ILI"` or `"ARI"`).

## Main choices (all settings in [config.yaml](config.yaml))
- **Season**: week 40 to week 20 of the next year; weeks 21-39 belong to no season.
- **COVID**: seasons 2020/21 and 2021/22 and the weeks 2020-W10 to W20 stay in the data (`covid`, `covid_week`).
- **Cleaning** (`value_clean`): spikes (more than 2x every week in the 4 weeks before and after) are capped at the
  highest of those weeks, dips (less than 1/4 of every week in the 4 weeks before and after, all above 10 and
  above the location's 25th percentile) are raised to the lowest, gaps of at most 2 weeks are interpolated.
  All three only in the season weeks (W40-W20). The original values are kept in `value`.
- **Model input**: the reported values up to the forecast date, cleaned at every forecast date with only the weeks
  up to it (the same rules as `value_clean`, so no information from after the forecast date). From 2023-11-19
  the ERVISS data as published at that date (ECDC snapshots, with that date's revisions and late reports),
  before it the latest data. `itpT`: all gaps interpolated, each location from its first week; `itpF`: gaps left as NaN
  (as epi-tsfm). A location needs at least 52 reported weeks; if its last 1-2 weeks are missing, the last value is
  carried forward (as TSFM-ensemble-influcast), if more are missing it is not forecast at that date.
- **Forecasts**: horizons 1–8 (RespiCast: 1–4), 23 quantiles, RespiCast format; every Sunday from week 36 to week 19 of the
  finished, non-COVID seasons from 2017/18 (2019/20 only until 2020-W09, before the COVID weeks): 242 dates.

## Setup
```bash
pip install -r requirements.txt                       # data, notebooks, plots (Python >= 3.10)
# models: Python 3.11, CPU torch first
uv venv --python 3.11 <venv>
uv pip install --python <venv> --index-url https://download.pytorch.org/whl/cpu torch==2.15.0
uv pip install --python <venv> -r requirements-models.txt
```
TabPFN-TS uses the Prior Labs API (`TABPFN_ACCESS_TOKEN`) or runs on CPU (`tabpfn_mode: local`).

## Weekly pipeline
Every week from W36 to W19, GitHub Actions ([.github/workflows/weekly.yml](.github/workflows/weekly.yml)) downloads
the new data, rebuilds `target-data/processed/`, forecasts the new week with the three models on all the historical
data (as the backtest, in the same folders), commits and opens an issue. Locally: `python code/run_weekly.py`.
See [docs/04_weekly.md](docs/04_weekly.md).

## Structure
```
config.yaml              all settings
code/tsfm_europe/        package: download, preprocess, model input (data), model wrappers, common
code/                    scripts of the steps
notebooks/               data exploration and preprocessing, step by step
target-data/             raw and processed data
model-output/            forecasts
figures/, results/       figures and tables of the notebooks and plots
docs/                    one page per step
```
