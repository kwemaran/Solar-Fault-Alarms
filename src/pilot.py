"""Create a local monthly audit from one site's quarter-hour AC readings."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def audit(file, start, end, site_kw=None):
    """Fit equipment references before start; rank consecutive-day cases during [start, end)."""
    rows = pd.read_csv(file, usecols=["timestamp", "inverter", "ac_kw"], dtype={"inverter": str})
    rows["timestamp"] = pd.to_datetime(rows.timestamp, errors="raise")
    if rows.inverter.isna().any() or rows.timestamp.isna().any():
        raise ValueError("Missing device or timestamp")
    if rows.duplicated(["timestamp", "inverter"]).any():
        raise ValueError("Duplicate inverter timestamps")
    if not rows.timestamp.dt.floor("15min").equals(rows.timestamp):
        raise ValueError("Expected quarter-hour grid in plant local time")
    if end <= start:
        raise ValueError("End must follow start")
    if site_kw is not None and (not np.isfinite(site_kw) or site_kw <= 0):
        raise ValueError("Expected a positive site capacity in kW")
    rows["ac_kw"] = pd.to_numeric(rows.ac_kw, errors="raise")
    rows = rows[np.isfinite(rows.ac_kw) & (rows.ac_kw >= 0)]
    rows = rows[rows.timestamp.dt.hour.between(8,15) & (rows.timestamp < end)].copy()
    # Normalize each channel before taking the median. A large inverter dropping
    # out of the reporting group should not change the effective fleet size.
    early = rows[(rows.timestamp < start) & (rows.ac_kw > 0)]
    refs = early.groupby("inverter").agg(scale_kw=("ac_kw","median"),
        calibration_days=("timestamp",lambda t:t.dt.normalize().nunique()))
    refs = refs[refs.calibration_days >= 7]
    target = rows[rows.timestamp >= start].copy().join(refs, on="inverter")
    target["relative"] = target.ac_kw / target.scale_kw
    peers = target.groupby("timestamp").relative
    target["peer_level"] = peers.transform("median").where(peers.transform("count") >= 6)
    target["expected_kw"] = target.peer_level * target.scale_kw
    valid = target[target.expected_kw.gt(0)].copy()
    if valid.empty:
        raise ValueError("No scorable intervals: check dates, peer coverage and calibration history")
    valid["low"] = valid.ac_kw < .70*valid.expected_kw
    low = valid[valid.low].sort_values(["inverter","timestamp"]).copy()
    new = low.inverter.ne(low.inverter.shift()) | low.timestamp.diff().ne(pd.Timedelta(minutes=15))
    low["run"] = new.cumsum()
    low["shortfall_kwh"] = (low.expected_kw - low.ac_kw)*.25
    events = low.groupby("run").agg(inverter=("inverter","first"),first=("timestamp","min"),
                                    last=("timestamp","max"),slots=("timestamp","size"),
                                    estimated_kwh=("shortfall_kwh","sum"))
    events = events[events.slots >= 3].copy()
    # All bins are interval-start labeled. Confirmation follows the third complete bin.
    events["confirmed"] = events["first"] + pd.Timedelta(minutes=45)
    events["end"] = events["last"] + pd.Timedelta(minutes=15)
    events["day"] = events["first"].dt.normalize()
    new_case = events.inverter.ne(events.inverter.shift()) | events.day.diff().dt.days.gt(1)
    events["case_id"] = new_case.cumsum()
    cases = events.groupby("case_id").agg(inverter=("inverter","first"), onset=("first","min"),
        first_warning=("confirmed","min"), end=("end","max"), days=("day","nunique"),
        alerts=("day","size"), estimated_kwh=("estimated_kwh","sum")).sort_values("estimated_kwh",ascending=False)
    evidence = valid[["inverter","timestamp","ac_kw","peer_level","expected_kw"]].merge(
        low[["inverter","timestamp","run"]], how="left", on=["inverter","timestamp"])
    evidence = evidence.join(events["case_id"], on="run")
    evidence = evidence[evidence.case_id.notna()].drop(columns="run")
    quality = target.groupby("inverter").size().rename("valid_input_slots").to_frame()
    quality["scored_slots"] = valid.groupby("inverter").size().reindex(quality.index,fill_value=0)
    quality = quality.reindex(sorted(rows.inverter.unique()),fill_value=0).join(refs)
    if site_kw is not None:
        peak = rows.groupby("timestamp").ac_kw.sum().max()
        quality["site_capacity_kw"] = site_kw
        quality["max_reported_site_sum"] = peak
        quality["capacity_conflict"] = peak > 1.25 * site_kw
        if peak > 1.25 * site_kw:
            cases["estimated_kwh"] = np.nan
            events["estimated_kwh"] = np.nan
            evidence["relative_to_expected"] = evidence.ac_kw / evidence.expected_kw
            evidence = evidence.drop(columns=["ac_kw","expected_kw"])
            quality = quality.rename(columns={"scale_kw":"uncorroborated_channel_scale"})
            cases = cases.sort_values(["days","alerts","onset"],ascending=[False,False,True])
    return cases, events, quality, evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv",type=Path)
    parser.add_argument("start",type=pd.Timestamp)
    parser.add_argument("end",type=pd.Timestamp)
    parser.add_argument("output",type=Path)
    parser.add_argument("--site-kw",type=float,help="Site capacity for scale plausibility check")
    args = parser.parse_args()
    cases, events, quality, evidence = audit(args.csv,args.start,args.end,args.site_kw)
    args.output.mkdir(exist_ok=True,parents=True)
    for name,table in [("cases",cases),("events",events),("coverage",quality)]:
        table.to_csv(args.output / (name+".csv"))
    evidence.to_csv(args.output / "evidence.csv", index=False)
    print(f"{len(events)} alarms grouped into {len(cases)} cases")


if __name__ == "__main__":
    main()
