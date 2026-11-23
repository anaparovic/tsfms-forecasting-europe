"""
The baseline of the European forecasting hub RespiCast (respicast-quantileBaseline), in the format of our
forecasts, to score our models against it (rel_wis_vs_baseline in code/score.py), as TSFM-ensemble-influcast
does with Influcast-quantileBaseline.

    python code/respicast.py

RespiCast-SyndromicIndicators (github.com/european-modelling-hubs): ILI and ARI incidence per 100,000, horizons
1-4, the same 23 quantiles. Method (model-metadata): the median is the last data point, the intervals come from
past week-to-week increments. Forecasts from 2024-10-23 (seasons 2024/25 on).

A RespiCast origin_date is a Wednesday and its horizon 1 is the week ending 3 days before it, so it uses the data
published on the Friday 5 days after our forecast date (Sunday) and forecasts the same weeks: our forecast date =
origin_date - 10 days. Only our forecast dates (model-output/<target>/origins.csv) are kept. Writes
model-output/<target>/respicast-quantileBaseline_hub/<date>-respicast-quantileBaseline_hub.csv; dates that
already have a file are skipped.
"""
import json
import urllib.request

import pandas as pd

from tsfm_europe.common import OUTPUT_COLUMNS, ROOT, load_config

REPO = "european-modelling-hubs/RespiCast-SyndromicIndicators"
MODEL = "respicast-quantileBaseline"
LABEL = f"{MODEL}_hub"
LIST_URL = f"https://api.github.com/repos/{REPO}/contents/model-output/{MODEL}"
FILE_URL = f"https://raw.githubusercontent.com/{REPO}/main/model-output/{MODEL}/{{name}}"
SHIFT = pd.Timedelta(days=10)       # RespiCast origin_date (Wednesday) - our forecast date (Sunday)


def list_files():
    req = urllib.request.Request(LIST_URL, headers={"Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return sorted(e["name"] for e in json.load(r) if e["name"].endswith(".csv"))


def to_our_format(d, target):
    """RespiCast rows of one target -> our hub format (reference_date = our forecast date)."""
    d = d[d["target"] == f"{target} incidence"].copy()
    d["reference_date"] = pd.to_datetime(d["origin_date"]) - SHIFT
    d["target_end_date"] = pd.to_datetime(d["target_end_date"])
    d["target"] = f"{target}_incidence"
    d["output_type_id"] = d["output_type_id"].astype(float).round(3)
    expected = d["reference_date"] + pd.to_timedelta(7 * d["horizon"], unit="D")
    if (d["reference_date"].dt.dayofweek != 6).any() or (d["target_end_date"] != expected).any():
        raise ValueError("RespiCast dates do not match our forecast dates and horizons")
    return d[OUTPUT_COLUMNS].sort_values(["location", "horizon", "output_type_id"]).reset_index(drop=True)


def main():
    cfg = load_config()
    origins = {t: set(pd.read_csv(ROOT / "model-output" / t.lower() / "origins.csv", parse_dates=["origin"])["origin"])
               for t in cfg["targets"]}
    files = list_files()
    print(f"{MODEL}: {len(files)} files in RespiCast ({files[0][:10]} to {files[-1][:10]})")
    saved = {t: 0 for t in cfg["targets"]}
    for name in files:
        ours = pd.Timestamp(name[:10]) - SHIFT
        todo = [t for t in cfg["targets"] if ours in origins[t] and not
                (ROOT / "model-output" / t.lower() / LABEL / f"{ours.date()}-{LABEL}.csv").exists()]
        if not todo:
            continue
        d = pd.read_csv(FILE_URL.format(name=name))
        for t in todo:
            out = to_our_format(d, t)
            if out.empty:
                continue
            folder = ROOT / "model-output" / t.lower() / LABEL
            folder.mkdir(parents=True, exist_ok=True)
            out.to_csv(folder / f"{ours.date()}-{LABEL}.csv", index=False)
            saved[t] += 1
    for t in cfg["targets"]:
        n = len(list((ROOT / "model-output" / t.lower() / LABEL).glob("*.csv")))
        print(f"  {t}: {saved[t]} new, {n} forecast dates in model-output/{t.lower()}/{LABEL}/")


if __name__ == "__main__":
    main()
