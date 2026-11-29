"""Fit tuning-period references and turn consecutive flags into alarm events."""
import numpy as np
import pandas as pd

KEY = ["plant", "inverter"]


def fit(clean):
    """Fit a peak, peer multiplier and irradiation line for each inverter."""
    tune = clean[clean.period == "tune"].copy()
    med = tune.groupby(["plant", "timestamp"]).ac.transform("median")
    tune["ratio"] = tune.ac / med.where(med > 0)
    rows = []
    for (plant, inverter), d in tune.groupby(KEY):
        slope, intercept = np.polyfit(d.irr, d.ac, 1)
        rows.append(dict(plant=plant, inverter=inverter, peak=d.ac.max(),
                         typical=d.ratio.median(), slope=slope, intercept=intercept))
    return pd.DataFrame(rows)


def score(data, model):
    """Compute time-aligned alarm scores and expected healthy output."""
    x = data.merge(model, on=KEY, validate="many_to_one").sort_values(KEY+["timestamp"])
    group = x.groupby(["plant", "timestamp"])["observed"]
    x["median"] = group.transform("median").where(group.transform("count") >= 6)
    x["peer_expected"] = x["median"]*x.typical
    x["irr_expected"] = (x.slope*x.irr+x.intercept).clip(lower=0)
    x["static"] = x.observed/x.peak
    x["neighbor"] = x.observed/x.peer_expected.where(x.peer_expected > 0)
    return x


def alarms(x, method, threshold, n):
    """Start the alarm at confirmation and end after the last flagged sample."""
    hit = x.loc[x[method] < threshold].copy()
    new = hit.timestamp.diff().ne(pd.Timedelta(minutes=15)) | hit.inverter.ne(hit.inverter.shift())
    groups = hit.groupby(new.cumsum())
    events = groups.agg(plant=("plant","first"), inverter=("inverter","first"),
                        day=("day","first"), weather=("weather","first"),
                        start=("timestamp","first"), end=("timestamp","last"), size=("timestamp","size"))
    events = events.loc[events["size"] >= n].copy()
    events.start += pd.Timedelta(minutes=15*(n-1))
    events.end += pd.Timedelta(minutes=15)
    return events
