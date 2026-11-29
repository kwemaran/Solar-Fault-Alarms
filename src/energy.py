"""Integrate quarter-hour power over each known fault window."""
import pandas as pd


def estimates(x, truth):
    """Return one row per event and method; AC power is treated as interval kW."""
    rows = []
    for f in truth.itertuples():
        d = x[(x.inverter == f.inverter) & (x.timestamp >= f.start) & (x.timestamp < f.end)]
        for method in ["peer_expected", "irr_expected"]:
            loss = ((d[method]-d.observed)*.25).sum(min_count=len(d))
            rows.append(dict(inverter=f.inverter,start=f.start,weather=f.weather,method=method,
                             true_kwh=f.true_kwh, estimated_kwh=loss,
                             abs_pct_error=100*abs(loss-f.true_kwh)/f.true_kwh))
    return pd.DataFrame(rows)
