"""Evaluate confirmed alarm intervals against the independent injection log."""
import pandas as pd
from src.alarms import alarms


def metrics(events, truth, exposure):
    """Use half-open intervals. Count detected faults and unmatched alarms."""
    matched = set()
    delays = []
    for f in truth.itertuples():
        hits = events[(events.inverter == f.inverter) & (events.start < f.end) & (events.end > f.start)]
        if len(hits):
            matched.update(hits.index)
            delays.append(max(0, (hits.start.min()-f.start).total_seconds()/60))
    false = len(events)-len(matched)
    return dict(faults=len(truth), detected=len(delays), missed=len(truth)-len(delays),
                overlapping_alarms=len(matched), false_alarms=false, inverter_days=exposure,
                false_per_100=100*false/exposure, median_delay_min=pd.Series(delays,dtype=float).median())


def exposure(x):
    """Count distinct monitored inverter-days with at least one usable score."""
    return len(x[["plant","inverter","day"]].drop_duplicates())


def tune(x, truth):
    """Prefer 90% recall, then fewest false alarms. Otherwise maximize recall."""
    choices = {}
    rows = []
    for method, thresholds in {"static":[.1,.2,.3,.4,.5,.6,.7,.8], "neighbor":[.5,.6,.7,.75,.8,.85,.9]}.items():
        best = None
        for threshold in thresholds:
            for n in [2,3,4]:
                m = metrics(alarms(x,method,threshold,n),truth,exposure(x))
                recall = m["detected"]/m["faults"]
                rank = (max(0,.9-recall),m["false_alarms"],-recall,n,threshold)
                rows.append(dict(method=method,threshold=threshold,n=n,**m))
                if best is None or rank < best:
                    best = rank
                    choices[method] = threshold,n
    return choices, pd.DataFrame(rows)
