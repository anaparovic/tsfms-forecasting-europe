# Step 5 — Weekly real-time forecasts (GitHub Actions)

## What it does
Every week of the forecast window (W36 to W19) it downloads the new ERVISS and WHO FluID data, rebuilds
`target-data/processed/`, makes the forecasts of the new week with the three models and commits everything to
the repo. It opens a GitHub issue when the forecasts are done, when a model failed, or when the data did not
come out. It is the same flow as the weekly pipeline of ISI-TriFM-Respicast, without the ensemble and the
submission.

The weekly forecasts are made exactly as the retrospective ones (`code/backtest.py`), so they continue them:
- **input**: `make_input` on all the historical data up to the forecast date (from 2014/15), cleaned with only
  the weeks up to it, as in the backtest;
- **data**: the latest data on the day of the run, i.e. ECDC's Friday publication of that week, which is the
  snapshot the backtest uses for the same date (`publication_lag_days: 5`);
- **output**: the same folders and file names,
  `model-output/<target>/<Model>_<version>/<origin_date>-<Model>_<version>.csv`.

Runs: `weekly_versions` in `config.yaml` (`itpF`: Chronos_itpF, TimesFM_itpF) and TabPFN-TS_itpT (TabPFN-TS does
not accept NaN), for ILI and ARI.

## Files
| File | What it does |
|---|---|
| [.github/workflows/weekly.yml](../.github/workflows/weekly.yml) | schedule, jobs, artifacts, commit, issues |
| [code/data_import.py](../code/data_import.py) | download + build (step 1) |
| [code/check_new_data.py](../code/check_new_data.py) | current forecast date; is its week in the data, are the forecasts missing? writes `ready`, `origin`, `origin_date`, `in_window`, `already_done` to `$GITHUB_OUTPUT` |
| [code/run_forecasts.py](../code/run_forecasts.py) | forecasts of one date (`--origin`, `--models`, `--force`) |
| [code/weekly_report.py](../code/weekly_report.py) | adds the date to `model-output/<target>/weekly_origins.csv`, writes the summary of the issue |
| [code/run_weekly.py](../code/run_weekly.py) | all steps in one process, for a local machine or a server |
| [code/tsfm_europe/weekly.py](../code/tsfm_europe/weekly.py) | forecast date of a day, window, runs, output files |

## Forecast date of a run
The forecast date (Sunday) is the last observed week. ECDC publishes it on the Friday 5 days later, so a run on
any day forecasts the last Sunday at least 5 days before it: from Friday to Thursday the same date. A run is
**ready** when the ERVISS data of both targets reaches that Sunday and some forecast file of it is missing.
Dates outside W36–W19 are skipped by the schedule (a date given by hand is always run).

## Schedule (UTC)
| When | Why |
|---|---|
| Saturday 06:00 | main run, the day after ECDC's publication |
| Monday 06:00 | in case the data came out late |
| Tuesday 06:00 | last automatic try; opens an issue if the data is still missing |

A run that finds the forecasts already made does nothing. By hand: **Actions → weekly → Run workflow**, with
`origin` (a Sunday, empty = current one) and `force` (recompute).

## Jobs
1. **prepare**: `data_import.py` (download + build), `check_new_data.py`; if ready, uploads `target-data/raw/` and
   `target-data/processed/` as an artifact.
2. **models**: Chronos, TimesFM and TabPFN-TS in parallel (`fail-fast: false`), each with CPU torch and only its
   own package (versions of `requirements-models.txt`), cached Hugging Face weights; `run_forecasts.py`, then
   uploads only the new files.
3. **finish**: runs even if a model failed; collects the files, `weekly_report.py`, **one commit**
   "Weekly forecasts YYYY-MM-DD" (raw data, processed data, forecasts) and an issue.

The raw data is committed every week, so the git history keeps the data of every forecast date (also WHO FluID,
which has no snapshots).

## One-time setup
1. Push the repo (the workflow runs only from GitHub).
2. **Settings → Actions → General → Workflow permissions:** **Read and write**.
3. **Settings → Secrets and variables → Actions:** `TABPFN_ACCESS_TOKEN` (TabPFN-TS uses the Prior Labs API,
   `tabpfn_mode: client`); without it only TabPFN-TS fails.
4. Watch the repo's issues to get the e-mails. Test with a manual run first.

## Locally
```bash
python code/run_weekly.py                         # models venv (requirements-models.txt) + pyerviss
python code/run_weekly.py --origin 2026-11-29 --models Chronos TimesFM
```

## Good to know
- **Pull before working locally**: the bot commits every week, also `target-data/processed/`.
- **Inactive repos**: GitHub pauses scheduled workflows after 60 days without activity (in summer, outside the
  window, a manual run or any commit keeps it alive).
- The scores (`code/score.py`) and the RespiCast baseline (`code/respicast.py`) are not part of the weekly run.
