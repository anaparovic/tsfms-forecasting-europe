# Step 2 — The models

| model | wrapper | input versions | notes |
|---|---|---|---|
| Chronos-2 | `code/tsfm_europe/chronos_model.py` | itpT, itpF | 23 quantiles directly; only the series (no constant `target` column, unlike epi-tsfm) |
| TimesFM 2.5 | `code/tsfm_europe/timesfm_model.py` | itpT, itpF | interpolates NaN itself, so itpF ≈ itpT; `max_context` = longest series rounded up to a multiple of 32; q0.1–q0.9 sorted, then interpolated to 23 |
| TabPFN-TS | `code/tsfm_europe/tabpfnts_model.py` | itpT only | no NaN allowed; API (`TABPFN_ACCESS_TOKEN`) or local CPU; q0.1–q0.9 sorted, then interpolated to 23 |

## Model input (`code/tsfm_europe/data.py`, `make_input`)
- The reported values up to the forecast date (Sunday), every location separately, with its whole history,
  cleaned at that date with only the weeks up to it (`preprocess.clean_series`, the rules of `value_clean`):
  the last weeks are compared only with the weeks before them, so a spike in the last week is not capped yet,
  and a gap at the end is not interpolated (the last value is carried forward instead, see below).
- `itpT`: gaps interpolated, each location from its first reported week. `itpF`: gaps NaN, all locations from the
  first week in the data (as epi-tsfm).
- A location is forecast only if it reported at least `min_weeks` (52) weeks and its last report is at most
  `max_carried_forward` (2) weeks before the forecast date; the missing last weeks get the last value.

## Output
RespiCast format: `origin_date, target, target_end_date, horizon, location, output_type, output_type_id, value`,
`target` = "ILI incidence" / "ARI incidence". `origin_date` is the RespiCast round of the same data: the
Wednesday 10 days after the forecast date (last observed Sunday); horizon h is the week ending forecast date + 7 h
days; horizons 1–8 (RespiCast: 1–4), 23 quantiles (0.01 … 0.99). Saved values are not clipped or sorted;
`common.clean_quantiles` does that for scoring.

## Environment
Python 3.11, CPU torch, `requirements-models.txt` (versions as in epi-tsfm, TimesFM pinned to a commit).
