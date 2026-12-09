"""
Weekly step 2: is the ERVISS week of the current forecast date out, and does it still need forecasts?
Run after code/data_import.py (which downloads the latest data).

    python code/check_new_data.py                       # current forecast date
    python code/check_new_data.py --origin 2026-11-29   # a given forecast date (Sunday)

Writes ready=true|false, origin (forecast date, Sunday), origin_date (RespiCast label, Wednesday), in_window
and already_done to $GITHUB_OUTPUT (and stdout). ready = the data of every target reaches the forecast date,
some model x version file is missing (or --force) and, for the current date, the date is in the forecast
window W36-W19 (a date given with --origin is always run). Always exits 0 unless an error occurs.
"""
import argparse
import os

import pandas as pd

from tsfm_europe.common import ROOT, origin_date
from tsfm_europe.weekly import CFG, current_origin, in_window, last_reported_week, output_file, runs


def status(origin, targets, models=None):
    avail = {t: last_reported_week(t) >= origin for t in targets}
    missing = [(t, m, v) for t in targets for m, v in runs(models) if not output_file(t, m, v, origin).exists()]
    return avail, missing


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--origin", help="forecast date YYYY-MM-DD, a Sunday (default: the current one)")
    p.add_argument("--targets", nargs="+", default=CFG["targets"], choices=["ILI", "ARI"])
    p.add_argument("--force", action="store_true", help="ready even if all outputs already exist")
    args = p.parse_args()

    origin = pd.Timestamp(args.origin) if args.origin else current_origin()
    if origin.dayofweek != 6:
        p.error(f"{origin.date()} is not a Sunday")
    window = in_window(origin) or bool(args.origin)
    avail, missing = status(origin, args.targets)
    done = not missing
    ready = window and all(avail.values()) and (args.force or not done)

    last = {t: str(last_reported_week(t).date()) for t in args.targets}
    print(f"forecast date {origin.date()} (origin_date {origin_date(origin).date()}): in window={window}, "
          f"last ERVISS week {last}, data out={avail}, missing files={len(missing)} -> ready={ready}")
    lines = [f"ready={str(ready).lower()}", f"origin={origin.date()}", f"origin_date={origin_date(origin).date()}",
             f"in_window={str(window).lower()}", f"already_done={str(done).lower()}"]
    print("\n".join(lines))
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
