"""
All weekly steps in one process (for a local machine or a server): download -> build -> check -> forecasts -> report.
GitHub Actions runs the same steps in separate jobs (.github/workflows/weekly.yml).

    python code/run_weekly.py                          # current forecast date, all models
    python code/run_weekly.py --origin 2026-11-29      # a given forecast date (Sunday)
    python code/run_weekly.py --models Chronos TimesFM --no-download

Needs the model packages (requirements-models.txt) and, for TabPFN-TS, TABPFN_ACCESS_TOKEN.
"""
import argparse
import subprocess
import sys

import pandas as pd

from check_new_data import status
from data_import import import_data
from run_forecasts import run_origin
from tsfm_europe import MODELS
from tsfm_europe.common import ROOT
from tsfm_europe.weekly import CFG, current_origin, in_window


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--origin", help="forecast date YYYY-MM-DD, a Sunday (default: the current one)")
    p.add_argument("--targets", nargs="+", default=CFG["targets"], choices=["ILI", "ARI"])
    p.add_argument("--models", nargs="+", default=CFG["models"], choices=MODELS)
    p.add_argument("--force", action="store_true", help="recompute files that exist")
    p.add_argument("--no-download", action="store_true", help="use the raw data already in target-data/raw/")
    args = p.parse_args()

    origin = pd.Timestamp(args.origin) if args.origin else current_origin()
    if origin.dayofweek != 6:
        p.error(f"{origin.date()} is not a Sunday")
    if not args.origin and not in_window(origin):
        print(f"{origin.date()} is outside the forecast window (W{CFG['first_origin_week']}-W{CFG['last_origin_week']})")
        return

    import_data(args.targets, download=not args.no_download)
    avail, missing = status(origin, args.targets, args.models)
    if not all(avail.values()):
        print(f"the data of {origin.date()} is not out yet: {avail}")
        return
    if not missing and not args.force:
        print(f"all forecasts of {origin.date()} exist")
        return

    failed = run_origin(origin, args.targets, args.models, args.force)
    report = [sys.executable, str(ROOT / "code" / "weekly_report.py"), "--origin", str(origin.date()),
              "--targets", *args.targets]
    subprocess.run(report, check=False)
    if failed:
        raise SystemExit(f"failed models: {failed}")


if __name__ == "__main__":
    main()
