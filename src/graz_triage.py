"""Compare issuing a rolling warning immediately with requiring a current deficit."""
from pathlib import Path

import pandas as pd

from src.graz_persistence import prepare

QUARTER = pd.Timedelta(minutes=15)
OUT = Path("results/graz")


def episodes(active):
    """Start a new review whenever a positive flag follows an inactive bin."""
    run_id = active.ne(active.shift()).cumsum()
    for _, run in active[active].groupby(run_id):
        yield run.index


def run():
    holdout, limit, labels = prepare()
    ratio = holdout.target
    latest = ratio.lt(limit.target)
    rolling = ratio.rolling(8).mean().lt(limit.target)
    labels = labels.reindex(ratio.index)
    cases, summary = [], []
    for name, active in [("rolling", rolling), ("rolling_and_latest", rolling & latest)]:
        openings = []
        for indexes in episodes(active):
            i = indexes[0]
            openings.append(i)
            cases.append(dict(rule=name, opened=i + QUARTER, last_flag=indexes[-1] + QUARTER,
                              flagged_bins=len(indexes), first_ratio=ratio.loc[i],
                              first_bin_label=labels.loc[i], final_bin_label=labels.loc[indexes[-1]],
                              shading_bins=int(labels.loc[indexes].eq(2).sum())))
        shading = active & labels.eq(2)
        summary.append(dict(rule=name, flagged_bins=int(active.sum()), reviews=len(openings),
                            openings_normal=int(labels.loc[openings].eq(0).sum()),
                            openings_shading=int(labels.loc[openings].eq(2).sum()),
                            openings_mixed=int(labels.loc[openings].isna().sum()),
                            openings_other=int(labels.loc[openings].gt(2).sum()),
                            first_shading_bin_confirmation=(ratio.index[shading]+QUARTER).min()))
    pd.DataFrame(cases).to_csv(OUT/"triage-cases.csv", index=False, float_format="%.5f",
                               na_rep="mixed_or_unknown")
    df = pd.DataFrame(summary)
    df.to_csv(OUT/"triage-summary.csv", index=False)
    print(df.to_string(index=False))


if __name__ == "__main__":
    run()
