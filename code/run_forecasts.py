"""
Weekly step 3: the forecasts of one forecast date with the latest data (target-data/processed/), for every
target and model x version of config.yaml (`weekly_versions`; TabPFN-TS always itpT). The same input, folders
and file names as code/backtest.py, so the weekly forecasts continue the retrospective ones:
model-output/<target>/<model>_<version>/<origin_date>-<model>_<version>.csv. Files that exist are skipped.

    python code/run_forecasts.py --origin 2026-11-29
    python code/run_forecasts.py --origin 2026-11-29 --models Chronos --force

Exits 1 if a model failed (the others still run).
"""
import argparse
import time
import traceback

import pandas as pd

from tsfm_europe import MODELS, get_model
from tsfm_europe.common import ROOT
from tsfm_europe.data import load_data, make_input
from tsfm_europe.weekly import CFG, output_file, runs


def run_origin(origin, targets, models, force=False, tabpfn_mode=CFG["tabpfn_mode"]):
    """Forecasts of one date; returns the models that failed."""
    origin = pd.Timestamp(origin)
    data = {t: load_data(t, ROOT) for t in targets}
    failed = []
    for model_name in models:
        todo = [(t, v) for t in targets for m, v in runs([model_name])
                if force or not output_file(t, m, v, origin).exists()]
        if not todo:
            print(f"{model_name}: all files of {origin.date()} exist")
            continue
        try:
            model = get_model(model_name, **({"mode": tabpfn_mode} if model_name == "TabPFN-TS" else {}))
            for target, version in todo:
                start = time.time()
                x = make_input(data[target], origin, target, version)
                f = output_file(target, model_name, version, origin)
                f.parent.mkdir(parents=True, exist_ok=True)
                model.forecast(x).to_csv(f, index=False)
                print(f"{model_name}_{version} {target} {origin.date()}: {x['location'].nunique()} locations, "
                      f"{time.time() - start:.0f} s -> {f.relative_to(ROOT)}", flush=True)
        except Exception:
            traceback.print_exc()
            failed.append(model_name)
    return failed


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--origin", required=True, help="forecast date YYYY-MM-DD, a Sunday")
    p.add_argument("--targets", nargs="+", default=CFG["targets"], choices=["ILI", "ARI"])
    p.add_argument("--models", nargs="+", default=CFG["models"], choices=MODELS)
    p.add_argument("--force", action="store_true", help="recompute files that exist")
    p.add_argument("--tabpfn_mode", default=CFG["tabpfn_mode"], choices=["client", "local"])
    args = p.parse_args()
    if pd.Timestamp(args.origin).dayofweek != 6:
        p.error(f"{args.origin} is not a Sunday")
    failed = run_origin(args.origin, args.targets, args.models, args.force, args.tabpfn_mode)
    if failed:
        raise SystemExit(f"failed models: {failed}")


if __name__ == "__main__":
    main()
