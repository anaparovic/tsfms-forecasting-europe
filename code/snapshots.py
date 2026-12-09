"""
Step 1b: the ERVISS data as published at every forecast date of the backtest (ECDC's weekly snapshots, through
pyerviss `as_of`), so the forecasts see the data with the revisions and the late reports of that date.

    python code/snapshots.py            # ILI and ARI
    python code/snapshots.py --targets ILI

A forecast date (Sunday) uses the data published `publication_lag_days` (5) days later, the Friday on which ECDC
publishes that week. Snapshots start on 2023-11-24; earlier forecast dates use the latest data. Writes
target-data/snapshots/<target>/<forecast date>.csv (ERVISS rows, total age group, as in target-data/raw/erviss/)
and model-output/<target>/origins.csv (every forecast date and the data it uses). Snapshots never change, so
dates that already have a file are skipped.
"""
import argparse
import warnings

import pandas as pd
import pyerviss as pv

from tsfm_europe.common import ROOT, load_config, origin_date
from tsfm_europe.data import forecast_origins, forecast_seasons, snapshot_file


def main():
    cfg = load_config()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--targets", nargs="+", default=cfg["targets"], choices=["ILI", "ARI"])
    args = p.parse_args()
    lag = pd.Timedelta(days=cfg["publication_lag_days"])
    get = {"ILI": pv.get_ili, "ARI": pv.get_ari}

    for target in args.targets:
        first = pd.Timestamp(pv.list_vintages(target.lower())[0])
        origins = forecast_origins(forecast_seasons(target, ROOT))
        origins["as_of"] = origins["origin"] + lag
        origins["data"] = "latest"
        n_new = 0
        for i, row in origins[origins["as_of"] >= first].iterrows():
            f = snapshot_file(target, row["origin"], ROOT)
            if not f.exists():
                f.parent.mkdir(parents=True, exist_ok=True)
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always")
                    df = get[target](age_groups="total", as_of=row["as_of"].date())
                for w in caught:        # pyerviss warns e.g. when ECDC published no snapshot for a while
                    if w.category is UserWarning:
                        print(f"  {row['origin'].date()}: {w.message}")
                df[df["country_code"] != "EU"].to_csv(f, index=False)
                n_new += 1
            vintage = pd.read_csv(f, usecols=["vintage"], parse_dates=["vintage"])["vintage"].max()
            origins.loc[i, "data"] = f"snapshot {vintage.date()}"
        out = ROOT / "model-output" / target.lower() / "origins.csv"
        origins["origin_date"] = origins["origin"].map(origin_date)      # RespiCast round of the same data
        origins[["season", "origin", "origin_date", "year_week", "as_of", "data"]].to_csv(out, index=False)
        n_snap = (origins["data"] != "latest").sum()
        print(f"{target}: {len(origins)} forecast dates, {n_snap} with a snapshot ({n_new} new), "
              f"{len(origins) - n_snap} with the latest data -> {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
