"""Test whether same-plant string peers reveal a small aggregate shading loss."""
from pathlib import Path

import pandas as pd

from src.graz import load

OUT = Path("results/graz")
STEP = pd.Timedelta(minutes=15)


def peer_ratios(power):
    """Compare each string with the median of all three simultaneous peers."""
    out = {}
    for string in power:
        peers = power.drop(columns=string)
        median = peers.median(axis=1, skipna=False)
        out[string] = power[string].div(median.where(median > 0))
    return pd.DataFrame(out)


def confirm(ratios):
    """Require the same channel to stay below the cutoff on a regular grid."""
    return ratios.lt(.90).rolling(3, min_periods=3).sum().eq(3)


def run():
    target, twin = load("test"), load("train")
    cutoff = target.index.normalize().unique()[7]
    channels = pd.DataFrame({f"S{i}": target[f"S{i}_V"] * target[f"S{i}_A"]
                             for i in range(1, 5)})
    channels["twin"] = twin.watts
    channels["sun"] = target.SolRad
    # Pair all channels before aggregation so differences cannot reflect different slots.
    complete = channels.dropna()
    bins = complete.resample("15min")
    q = bins.mean().where(bins.count() >= 27)
    eligible = q.index.hour.isin(range(8, 16)) & q.sun.gt(20) & q.twin.gt(0)
    power = q[["S1", "S2", "S3", "S4"]].where(eligible, axis=0)
    raw = peer_ratios(power)
    raw["plant"] = power.sum(axis=1, min_count=4) / q.twin
    raw = raw.where(raw.notna().all(axis=1), axis=0)
    labels = target.anomaly_class.resample("15min")
    label = labels.min().where(labels.min().eq(labels.max()) &
                               labels.count().eq(target.resample("15min").size()))
    fit = raw[(raw.index < cutoff) & label.eq(0)]
    scale = fit.median()
    if scale.isna().any() or (scale <= 0).any():
        raise ValueError("Missing positive normal calibration")
    ratio = raw.loc[cutoff:] / scale
    # Index by confirmation time. Labels are used only for grading from this point.
    ratio.index = ratio.index + STEP
    label.index = label.index + STEP
    grade = label.reindex(ratio.index)
    physical = pd.read_csv(OUT / "physical-intervals.csv")
    event = physical.loc[physical.kind.eq("A5 shading")].squeeze()
    start, end = pd.Timestamp(event.start), pd.Timestamp(event.end)
    summary, cases, event_rows = [], [], []
    for method, columns in [("same_plant_strings", list(power)), ("whole_plant_twin", ["plant"])]:
        values = ratio[columns]
        flags = confirm(values)
        active = flags.any(axis=1)
        available = values.notna().all(axis=1).rolling(3).sum().eq(3)
        normal = available & grade.eq(0).rolling(3).sum().eq(3)
        inside = (values.index - 3 * STEP >= start) & (values.index <= end)
        openings = active & ~active.shift(fill_value=False)
        for _, block in flags[active].groupby(openings.cumsum()[active]):
            first = block.index[0]
            names = " ".join(block.columns[block.iloc[0]])
            cases.append(dict(method=method, opened=first, last_flag=block.index[-1],
                              bins=len(block), channels_at_open=names,
                              latest_label=grade.get(first), all_three_normal=bool(normal[first])))
        hits = active[active & inside]
        for t in values.index[available & inside]:
            event_rows.append(dict(method=method, confirmed_at=t,
                                   channels_below_for_three=" ".join(flags.columns[flags.loc[t]]),
                                   lowest_latest_ratio=values.loc[t].min()))
        summary.append(dict(method=method,calibration_bins=len(fit.dropna()),eligible=int(available.sum()),
                            all_normal_windows=int(normal.sum()),normal_flagged=int((normal & active).sum()),
                            normal_openings=int((normal & openings).sum()),total_openings=int(openings.sum()),
                            full_shading_windows=int((available & inside).sum()),shading_flags=len(hits),
                            first_full_shading=hits.index.min() if len(hits) else "",
                            delay_minutes=(hits.index.min()-start).total_seconds()/60 if len(hits) else None))
    for name,rows in [("summary",summary),("cases",cases),("event",event_rows)]:
        pd.DataFrame(rows).to_csv(OUT/f"string-peer-{name}.csv",index=False,float_format="%.5f")


if __name__ == "__main__":
    run()
