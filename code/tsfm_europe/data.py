"""Model input at a forecast date (origin), and the seasons and origins of the retrospective forecasts."""
import pandas as pd

from .common import FREQ, ROOT, check_input, load_config, target_name
from .preprocess import clean_series, weekly_values

_CFG = load_config()
MIN_WEEKS = _CFG["min_weeks"]
MAX_CARRIED = _CFG["max_carried_forward"]
VERSIONS = ("itpT", "itpF")
FIRST_ORIGIN_WEEK = _CFG["first_origin_week"]   # 4 weeks before the season starts, so an onset in W40 can be forecast
LAST_ORIGIN_WEEK = _CFG["last_origin_week"]     # horizon 1 is then W20, the last week of the season


def load_data(target, root=ROOT):
    # the reported `value` on the regular weekly grid (NaN = not reported); make_input cleans it at every
    # forecast date with only the weeks up to that date, so no information from after it is used
    d = pd.read_csv(f"{root}/target-data/processed/{target.lower()}.csv", parse_dates=["truth_date"])
    return (d.rename(columns={"truth_date": "date"})[["date", "location", "value"]]
            .sort_values(["location", "date"])
            .reset_index(drop=True))


def snapshot_file(target, origin, root=ROOT):
    """ERVISS data as published at a forecast date, saved by code/snapshots.py."""
    return root / "target-data" / "snapshots" / target.lower() / f"{pd.Timestamp(origin).date()}.csv"


def load_who(root=ROOT):
    return pd.read_csv(root / "target-data" / "raw" / "who" / "fluid_epi.csv", low_memory=False)


def data_at(target, origin, latest, who, root=ROOT):
    """
    The data a forecast at `origin` uses, and its version: the ERVISS snapshot of that date (with the latest
    WHO FluID data, which has no snapshots) if code/snapshots.py saved one, else `latest` (from load_data).
    """
    f = snapshot_file(target, origin, root)
    if _CFG["snapshots"] and f.exists():
        erviss = pd.read_csv(f, parse_dates=["date"])
        return weekly_values(erviss, who, target, _CFG), "snapshot"
    return latest, "latest"


def make_input(data, origin, target="ILI", version="itpT", min_weeks=MIN_WEEKS, max_carried=MAX_CARRIED):
    """
    Weekly series of every location up to `origin`, in the format of epi-tsfm.
    The reported values up to `origin` are cleaned here (spikes capped, dips raised, gaps of at most 2 weeks
    interpolated, as `value_clean`) using only the weeks up to `origin`: the last weeks are compared only
    with the weeks before them, and a gap at the end is not interpolated.
    itpT: gaps filled by linear interpolation, each location from its first reported week.
    itpF: gaps left as NaN, all locations from the first week in the data (as epi-tsfm).
    A location whose last reported week is at most `max_carried` weeks before `origin` gets its last value
    carried forward to `origin` (as TSFM-ensemble-influcast); one lagging more is not forecast at that date.
    A location also needs at least `min_weeks` reported weeks.
    """
    if version not in VERSIONS:
        raise ValueError(f"version must be one of {VERSIONS}")
    origin = pd.Timestamp(origin)
    if origin.dayofweek != 6:
        raise ValueError(f"origin {origin.date()} is not a Sunday")

    first_week = data["date"].min()
    parts = []
    for loc, g in data[data["date"] <= origin].groupby("location"):
        s = clean_series(g.set_index("date")["value"], _CFG)[0].dropna()
        if s.empty or len(s) < min_weeks:
            continue
        last = s.index.max()
        if (origin - last).days // 7 > max_carried:
            continue
        last_value = s.iloc[-1]
        start = first_week if version == "itpF" else s.index.min()
        s = s.reindex(pd.date_range(start, origin, freq=FREQ))
        if version == "itpT":
            s = s.interpolate(method="linear", limit_area="inside")
        s[s.index > last] = last_value      # weeks after the last report: last value carried forward
        parts.append(pd.DataFrame({
            "truth_date": s.index,
            "location": loc,
            "target": target_name(target),
            "value": s.to_numpy(dtype=float),
        }))
    if not parts:
        raise ValueError(f"no location can be forecast at {origin.date()}")

    df = pd.concat(parts, ignore_index=True)
    check_input(df, allow_nan=(version == "itpF"))
    return df


def forecast_seasons(target, root=ROOT, first_season=_CFG["first_forecast_season"]):
    """Finished, non-COVID seasons from `first_season` on (the first seasons are history only)."""
    info = pd.read_csv(f"{root}/target-data/processed/{target.lower()}_season_info.csv")
    seasons = info.loc[info["finished"] & ~info["covid"], "season"]
    return sorted(s for s in set(seasons) if s >= first_season)


def forecast_origins(seasons, first_week=FIRST_ORIGIN_WEEK, last_week=LAST_ORIGIN_WEEK):
    """
    Every Sunday from ISO week `first_week` of year y to `last_week` of y+1, for each season 'y/yy'.
    Season 2019/20 stops before the COVID weeks (from `covid_start`, 2020-W10): the first pandemic wave is not
    forecast, as the COVID seasons.
    """
    y0, w0 = (int(p) for p in _CFG["covid_start"].split("-W"))
    covid_start = pd.Timestamp.fromisocalendar(y0, w0, 7)
    rows = []
    for season in seasons:
        y = int(season[:4])
        start = pd.Timestamp.fromisocalendar(y, first_week, 7)
        end = pd.Timestamp.fromisocalendar(y + 1, last_week, 7)
        if start < covid_start <= end:
            end = covid_start - pd.Timedelta(weeks=1)
        for o in pd.date_range(start, end, freq=FREQ):
            iso = o.isocalendar()
            rows.append({"season": season, "origin": o, "year_week": f"{iso.year}-W{iso.week:02d}"})
    return pd.DataFrame(rows)
