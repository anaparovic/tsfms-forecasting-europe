"""
Weekly step 4: what the run of one forecast date produced. Adds the date to model-output/<target>/weekly_origins.csv
(the weekly counterpart of origins.csv: season, dates, the data used, the files made) and writes a Markdown
summary (for the GitHub issue).

    python code/weekly_report.py --origin 2026-11-29 --summary summary.md

Exits 1 if a model x version file is missing.
"""
import argparse

import pandas as pd

from tsfm_europe.common import ROOT
from tsfm_europe.weekly import CFG, describe, last_reported_week, output_file, runs


def downloaded_on():
    """Date in target-data/raw/SOURCES.md ("Downloaded on YYYY-MM-DD"), written by the download."""
    f = ROOT / "target-data" / "raw" / "SOURCES.md"
    first = f.read_text(encoding="utf-8").splitlines()[0] if f.exists() else ""
    return first.removeprefix("Downloaded on ").strip() or "unknown"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--origin", required=True, help="forecast date YYYY-MM-DD, a Sunday")
    p.add_argument("--targets", nargs="+", default=CFG["targets"], choices=["ILI", "ARI"])
    p.add_argument("--summary", help="Markdown file to write")
    args = p.parse_args()
    origin = pd.Timestamp(args.origin)
    info = describe(origin)

    lines = [f"Forecast date **{info['origin']}** ({info['year_week']}, season {info['season']}), "
             f"origin_date {info['origin_date']}", "", "| target | model | locations | file |", "|---|---|---|---|"]
    n_missing = 0
    for target in args.targets:
        made = []
        for m, v in runs():
            f = output_file(target, m, v, origin)
            if f.exists():
                n = pd.read_csv(f, usecols=["location"])["location"].nunique()
                made.append(f"{m}_{v}")
                lines.append(f"| {target} | {m}_{v} | {n} | `{f.relative_to(ROOT).as_posix()}` |")
            else:
                n_missing += 1
                lines.append(f"| {target} | {m}_{v} | **missing** | |")
        log = ROOT / "model-output" / target.lower() / "weekly_origins.csv"
        row = {**info, "last_week_in_data": last_reported_week(target).date(), "data_downloaded": downloaded_on(),
               "models": " ".join(made)}
        old = pd.read_csv(log, dtype=str) if log.exists() else pd.DataFrame()
        new = pd.DataFrame([row]).astype(str)
        if len(old):
            new = pd.concat([old[old["origin"] != str(info["origin"])], new], ignore_index=True)
        new.sort_values("origin").to_csv(log, index=False)

    text = "\n".join(lines) + "\n"
    print(text)
    if args.summary:
        with open(args.summary, "w", encoding="utf-8") as f:
            f.write(text)
    if n_missing:
        raise SystemExit(f"{n_missing} files missing")


if __name__ == "__main__":
    main()
