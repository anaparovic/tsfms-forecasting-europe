"""
Step 4: scores of the retrospective forecasts against the latest data, as in TSFM-ensemble-influcast
(code/backtest.py score).

    python code/score.py                                   # all targets, models and versions
    python code/score.py --targets ILI --seasons 2024/25 2025/26 --data snapshot
    python code/score.py --dir model-output/_lookahead     # forecasts in another folder

Per location x target x horizon x forecast date:
- wis: 2 x the mean quantile (pinball) loss over the 23 quantiles (lower is better)
- ae_median: absolute error of the median
- cov50 / cov95: 1 if the observation is inside the 25-75% / 2.5-97.5% interval (ideally 0.50 / 0.95 on average)
The quantiles are clipped at 0 and sorted first (clean_quantiles), as in the Influcast submission files.
Truth: the latest reported `value` (with all later revisions), as the final data in TSFM-ensemble-influcast.

The summary uses only the forecasts that every model x version has, so all are compared on the same set:
per target x model x version n, wis, ae, cov50, cov95 and rel_wis_vs_baseline (wis / wis of the model
`baseline_model` in config.yaml, empty while there is none). Writes results/backtest/scores.csv and
scores_summary.csv.
"""
import argparse

import numpy as np
import pandas as pd

from tsfm_europe.common import HORIZON, ROOT, clean_quantiles, load_config, origin_date


def final_truth(target, root=ROOT):
    """Latest reported value of every location and week (not cleaned)."""
    d = pd.read_csv(root / "target-data" / "processed" / f"{target.lower()}.csv", parse_dates=["truth_date"])
    return d.dropna(subset=["value"])[["location", "truth_date", "value"]].rename(columns={"value": "truth"})


def score_file(pred, truth):
    pred = clean_quantiles(pred[pred["horizon"].between(1, HORIZON)])
    m = pred.merge(truth, left_on=["location", "target_end_date"], right_on=["location", "truth_date"])
    if m.empty:
        return pd.DataFrame()
    q, y, x = m["output_type_id"].astype(float), m["truth"], m["value"].astype(float)
    m["pinball"] = np.where(y >= x, q * (y - x), (1 - q) * (x - y))
    key = ["location", "horizon"]
    out = m.groupby(key)["pinball"].mean().mul(2).rename("wis").reset_index()   # WIS = 2 x mean quantile loss
    w = m.pivot_table(index=key, columns="output_type_id", values="value").reset_index()
    w.columns = [c if isinstance(c, str) else round(float(c), 3) for c in w.columns]
    w = w.merge(m[key + ["truth"]].drop_duplicates(key), on=key)
    w["cov50"] = ((w[0.25] <= w["truth"]) & (w["truth"] <= w[0.75])).astype(float)
    w["cov95"] = ((w[0.025] <= w["truth"]) & (w["truth"] <= w[0.975])).astype(float)
    w["ae_median"] = (w[0.5] - w["truth"]).abs()
    return out.merge(w[key + ["truth", "cov50", "cov95", "ae_median"]], on=key)


def main():
    cfg = load_config()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--targets", nargs="+", default=cfg["targets"], choices=["ILI", "ARI"])
    p.add_argument("--models", nargs="+", help="default: every model folder found")
    p.add_argument("--versions", nargs="+", default=cfg["versions"] + ["hub"],
                   help="hub = forecasts of the RespiCast hub (code/respicast.py)")
    p.add_argument("--seasons", nargs="+", help="e.g. 2024/25 (default: all)")
    p.add_argument("--data", default="all", choices=["all", "latest", "snapshot"],
                   help="only the forecast dates with the latest data or with a snapshot (origins.csv)")
    p.add_argument("--dir", default="model-output", help="folder with <target>/<Model>_<version>/")
    args = p.parse_args()

    rows = []
    for target in args.targets:
        truth = final_truth(target)
        origins = pd.read_csv(ROOT / "model-output" / target.lower() / "origins.csv", parse_dates=["origin"])
        origins["data_version"] = np.where(origins["data"] == "latest", "latest", "snapshot")
        if args.seasons:
            origins = origins[origins["season"].isin(args.seasons)]
        if args.data != "all":
            origins = origins[origins["data_version"] == args.data]
        origins["origin_date"] = origins["origin"].map(origin_date)
        info = origins.set_index("origin_date")[["season", "data_version"]]
        for folder in sorted((ROOT / args.dir / target.lower()).glob("*_*")):
            model, version = folder.name.rsplit("_", 1)
            if not folder.is_dir() or version not in args.versions or (args.models and model not in args.models):
                continue
            for f in sorted(folder.glob("*.csv")):
                pred = pd.read_csv(f, parse_dates=["origin_date", "target_end_date"])
                origin = pred["origin_date"].iloc[0] if len(pred) else None
                if origin not in info.index:
                    continue
                s = score_file(pred, truth)
                if len(s):
                    rows.append(s.assign(target=target, model=model, version=version, origin_date=origin,
                                         season=info.loc[origin, "season"],
                                         data_version=info.loc[origin, "data_version"]))
    if not rows:
        raise SystemExit("nothing to score")

    out_dir = ROOT / "results" / "backtest"
    out_dir.mkdir(parents=True, exist_ok=True)
    scores = pd.concat(rows, ignore_index=True)[
        ["target", "model", "version", "season", "data_version", "origin_date", "location", "horizon",
         "truth", "wis", "ae_median", "cov50", "cov95"]]
    scores.to_csv(out_dir / "scores.csv", index=False)

    # compare on the forecasts common to all models
    key = ["target", "location", "horizon", "origin_date"]
    n_models = scores.groupby(["model", "version"]).ngroups
    common = scores.groupby(key).filter(lambda d: len(d) == n_models)
    summary = (common.groupby(["target", "model", "version"])
               .agg(n=("wis", "size"), wis=("wis", "mean"), ae=("ae_median", "mean"),
                    cov50=("cov50", "mean"), cov95=("cov95", "mean")).reset_index())
    base = summary[summary["model"] == cfg.get("baseline_model")].groupby("target")["wis"].min()
    summary["rel_wis_vs_baseline"] = summary["wis"] / summary["target"].map(base)
    summary = summary.sort_values(["target", "wis"])
    summary.to_csv(out_dir / "scores_summary.csv", index=False)
    print(f"{len(scores)} scores, {len(common)} common to all {n_models} model x version -> {out_dir.relative_to(ROOT)}")
    print(summary.to_string(index=False, float_format=lambda x: f"{x:.3f}"))


if __name__ == "__main__":
    main()
