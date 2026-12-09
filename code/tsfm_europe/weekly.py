"""
Weekly real-time forecasts: the forecast date of the current week, whether its data is out, and which
model x version files it needs. Used by code/check_new_data.py, run_forecasts.py, weekly_report.py and run_weekly.py.

A forecast date (Sunday) is the last observed week. ECDC publishes that week on the Friday `publication_lag_days`
(5) days later, so on any day the current forecast date is the last Sunday at least 5 days ago: on Saturday the
Sunday 6 days before, until the next Friday. The forecasts are the same as in the backtest (code/backtest.py):
the same input (make_input on the data published at the forecast date), the same folders and file names.
"""
from datetime import date

import pandas as pd

from .common import ROOT, forecast_file, load_config, origin_date

CFG = load_config()


def current_origin(today=None, lag_days=CFG["publication_lag_days"]):
    """The last Sunday whose data ECDC has published by `today`."""
    d = pd.Timestamp(today or date.today()) - pd.Timedelta(days=lag_days)
    return d - pd.Timedelta(days=(d.dayofweek + 1) % 7)


def in_window(origin, cfg=CFG):
    """Forecast dates of the backtest: ISO week first_origin_week (W36) to last_origin_week (W19)."""
    week = pd.Timestamp(origin).isocalendar().week
    return week >= cfg["first_origin_week"] or week <= cfg["last_origin_week"]


def season_of(origin, cfg=CFG):
    """Season a forecast date belongs to (W36-W39 already count for the season starting in W40)."""
    iso = pd.Timestamp(origin).isocalendar()
    y = iso.year if iso.week >= cfg["first_origin_week"] else iso.year - 1
    return f"{y}/{str(y + 1)[-2:]}"


def runs(models=None, cfg=CFG):
    """(model, version) pairs of the weekly forecasts; TabPFN-TS always uses itpT (it does not accept NaN)."""
    out = []
    for m in models or cfg["models"]:
        for v in (["itpT"] if m == "TabPFN-TS" else cfg["weekly_versions"]):
            out.append((m, v))
    return out


def output_file(target, model, version, origin, root=ROOT):
    label = f"{model}_{version}"
    return forecast_file(root / "model-output" / target.lower() / label, pd.Timestamp(origin), label)


def last_reported_week(target, root=ROOT):
    """Last week in the downloaded ERVISS data (target-data/raw/erviss/<target>_total.csv)."""
    d = pd.read_csv(root / "target-data" / "raw" / "erviss" / f"{target.lower()}_total.csv",
                    usecols=["date", "value"], parse_dates=["date"])
    return d.dropna(subset=["value"])["date"].max()


def describe(origin):
    o = pd.Timestamp(origin)
    iso = o.isocalendar()
    return {"season": season_of(o), "origin": o.date(), "origin_date": origin_date(o).date(),
            "year_week": f"{iso.year}-W{iso.week:02d}"}
