"""External transfer check on physically induced PV faults at FH Campus 02."""
from pathlib import Path
import hashlib
import pandas as pd

ROOT = Path("data/graz")
OUT = Path("results/graz")
HASHES = {"train":"e3988220cca7a50f1f25fd0c5d4e0012", "test":"aa39c33f80e192563f44449ae5eb9f0b"}
LABELS = {1:"A4 shading", 2:"A5 shading", 3:"tilt mismatch"}


def load(name):
    """Use the release's native time bins and sum simultaneous string V × I in watts."""
    file = ROOT / (name+".csv")
    assert hashlib.md5(file.read_bytes()).hexdigest() == HASHES[name]
    data = pd.read_csv(file, parse_dates=["timestamp"]).set_index("timestamp").sort_index()
    data.index = data.index.floor("30s")
    # Count each 30-second slot once; exclude ambiguous slots.
    data = data[~data.index.duplicated(keep=False)].copy()
    strings = [data[f"S{i}_A"]*data[f"S{i}_V"] for i in range(1,5)]
    data["watts"] = pd.concat(strings, axis=1).sum(axis=1,min_count=4)
    return data


def run():
    OUT.mkdir(exist_ok=True)
    target, twin = load("test"), load("train")
    assert twin.anomaly_class.eq(0).all()
    x = target.join(twin.watts.rename("twin"), how="left")
    bins = x[["watts","twin","SolRad"]].resample("15min")
    q = bins.mean().where(bins.count() >= 27).dropna()
    q = q[q.index.hour.isin(range(8,16)) & (q.SolRad > 20) & (q.twin > 0)]
    days = x.index.normalize().unique()
    cutoff = days[7]
    clean = x.anomaly_class.resample("15min").max().eq(0)
    cal = q[(q.index < cutoff) & clean.reindex(q.index)]
    assert len(cal) > 0
    typical = (cal.watts/cal.twin).median()
    peak = cal.watts.max()
    # Descriptive full-campaign contrast, including the calibration period.
    # Restrict to homogeneous labels and never fit a threshold on these outcomes.
    label_bins = x.anomaly_class.resample("15min")
    homogeneous = label_bins.min().where(label_bins.min() == label_bins.max())
    physical = q.join(homogeneous.rename("label"))
    physical = physical[physical.label.isin(LABELS)].copy()
    physical["kind"] = physical.label.map(LABELS)
    physical["raw_ratio"] = physical.watts / physical.twin
    physical.groupby("kind").raw_ratio.agg(["count","min","median","max"]).to_csv(
        OUT / "whole-campaign-physical-bins.csv")
    q = q[q.index >= cutoff].copy()
    q["peer_ratio"] = q.watts/(typical*q.twin)
    # A flag becomes available only after the complete quarter hour.
    grid = pd.date_range(q.index.min(), q.index.max(), freq="15min")
    ends = {}
    for method, hit, n in [("neighbor",q.peer_ratio < .7,3),("static",q.watts < .5*peak,4)]:
        confirmed = hit.reindex(grid,fill_value=False).rolling(n).sum().eq(n)
        ends[method] = grid[confirmed] + pd.Timedelta(minutes=15)
    x = x.loc[cutoff:]
    labels = x.anomaly_class
    breaks = labels.ne(labels.shift()) | x.index.to_series().diff().ne(pd.Timedelta(seconds=30))
    rows = []
    for _, event in x[labels.isin(LABELS)].groupby(breaks.cumsum()):
        start, end = event.index[0], event.index[-1]+pd.Timedelta(seconds=30)
        samples = q[(q.index >= start) & (q.index+pd.Timedelta(minutes=15) <= end)]
        row = dict(kind=LABELS[event.anomaly_class.iloc[0]], start=start, end=end,
                   minutes=(end-start).total_seconds()/60, full_daytime_bins=len(samples),
                   median_peer_ratio=samples.peer_ratio.median())
        for method, times in ends.items():
            row[method+"_active"] = ((times >= start) & (times < end)).any()
        rows.append(row)
    events = pd.DataFrame(rows)
    events.to_csv(OUT/"physical-intervals.csv",index=False)
    summary = events.groupby("kind").agg(intervals=("start","size"), minutes=("minutes","sum"),
             neighbor_overlaps=("neighbor_active","sum"), static_overlaps=("static_active","sum"),
             max_duration_min=("minutes","max"))
    summary.to_csv(OUT/"summary.csv")
    print("First held-out date:",cutoff,"calibration bins:",len(cal),"ratio:",typical,"peak W:",peak)
    print(summary)
    print("Longest labeled runs:")
    print(events.nlargest(5,"minutes").to_string(index=False))


if __name__ == "__main__":
    run()
