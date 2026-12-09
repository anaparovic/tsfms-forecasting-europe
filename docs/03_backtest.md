# Step 3 — Retrospective forecasts and plots

```bash
python code/snapshots.py                                              # data env (pyerviss), once
python code/backtest.py --model Chronos --target ILI                  # itpF by default
python code/backtest.py --model TabPFN-TS --target ILI --version itpT
python code/backtest.py --model TimesFM --target ARI --seasons 2024/25 --locations BE NL
python code/plot_forecasts.py --seasons 2017/18 2024/25 [--models Chronos TimesFM TabPFN-TS]
```

- **Seasons**: finished, non-COVID seasons from `first_forecast_season` (2017/18): 2017/18, 2018/19, 2019/20,
  2022/23, 2023/24, 2024/25, 2025/26.
- **Forecast dates**: every Sunday from W36 (4 weeks before the season, so an onset in W40 can be forecast) to W19
  (horizon 1 is then W20); 36 per season, except 2019/20, which stops at 2020-W09 before the COVID weeks
  (26 dates): 242 in all (`model-output/<target>/origins.csv`).
- **Output**: `model-output/<target>/<Model>_<version>/<origin_date>-<Model>_<version>.csv`, named, as in
  RespiCast, by the `origin_date` (forecast date + 10 days; `origins.csv` has both). Dates that already have a
  file are skipped, so a stopped run can be restarted. A run with `--locations` goes to
  `model-output/<target>/subsets/<Model>_<version>_<locations>/`, so it does not block the full run.
- **Data**: the ERVISS data as published at each forecast date, with the revisions and late reports of that
  date (`python code/snapshots.py`, before the backtest): a forecast date (Sunday) uses ECDC's snapshot of the
  Friday after it (`publication_lag_days: 5`), saved in `target-data/snapshots/<target>/<date>.csv` (local only,
  not in git, rebuilt by the script). ECDC's snapshots start on 2023-11-24, so 98 of the 242 forecast dates
  (from 2023-11-19) use a snapshot and the earlier ones the latest data; the WHO FluID locations (CH, GB) have
  no snapshots and always use the latest data. `model-output/<target>/origins.csv` lists the data of every
  date (`latest` or `snapshot <date>`). In both cases the data are cut and cleaned at the forecast date.
  Forecasts are scored against the latest data.
- **Plots**: 5 forecast dates per country and season, from 8 weeks before to 8 weeks after the highest week; with
  `--events <season_events.csv>` of the EWS repository, from 3 weeks before onset B to end A.

## Scores
`python code/score.py [--targets ILI] [--seasons 2024/25 2025/26] [--data snapshot]` scores the forecasts as
TSFM-ensemble-influcast does (`code/backtest.py score` there):
- **Truth**: the latest reported `value` (with all later revisions, not cleaned).
- **Quantiles** clipped at 0 and sorted first (`clean_quantiles`), as in the Influcast submission files.
- **Metrics**, per location × target × horizon × forecast date: **wis** = 2 × the mean quantile (pinball) loss
  over the 23 quantiles (lower is better); **ae_median**, the absolute error of the median; **cov50 / cov95**,
  whether the observation is inside the 25–75% / 2.5–97.5% interval (ideally 0.50 / 0.95 on average).
- **Summary** only on the forecasts that every model × version has, so all are compared on the same set: per
  target × model × version `n, wis, ae, cov50, cov95, rel_wis_vs_baseline` (wis / wis of `baseline_model` in
  config.yaml; below 1 = better than the baseline).
- **Baseline**: `respicast-quantileBaseline` of the European hub RespiCast-SyndromicIndicators (as
  TSFM-ensemble-influcast uses Influcast-quantileBaseline), saved by `python code/respicast.py` in
  `model-output/<target>/respicast-quantileBaseline_hub/` as in RespiCast (version `hub`). Method: the median is
  the last data point, the intervals come from past week-to-week increments (Cramer et al. 2022, Sherratt et al.
  2023). It exists from 2024-10-23, i.e. for 67 of our forecast dates (2024/25 from 2024-10-13, 2025/26). A
  RespiCast `origin_date` (Wednesday) is our forecast date + 10 days, the `origin_date` of our files: it uses the
  same Friday publication and forecasts the same weeks. Its median equals the value in our snapshot of that date for the ERVISS countries;
  for CH and GB it uses FluID snapshots, which we do not have (we use the latest FluID data).
  Since the summary keeps only the forecasts common to all models, scoring with the baseline restricts it to
  those dates; `--models Chronos TimesFM TabPFN-TS` scores all seasons without it.
- Output: `results/backtest/scores.csv` (one row per forecast, with season and data version) and
  `results/backtest/scores_summary.csv`.

`model-output/ili_raw_value/` (local only, not in git) holds the first forecasts, made on the raw `value`
instead of `value_clean`. `model-output/_lookahead/` (local only, not in git) holds the forecasts made with
`value_clean` of the whole series, whose cleaning looked up to 4 weeks after the forecast date.
