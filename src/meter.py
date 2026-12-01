"""Compare two explanations for alarms against an independently measured plant total."""
from pathlib import Path

import pandas as pd

from src.california import load_site, weather_days


def prepare(folder=Path("data/california")):
    """Use complete 24-inverter daytime intervals for meter calibration and replay."""
    power, irr = load_site(folder)
    meter = pd.read_csv(folder / "meter.csv", parse_dates=["measured_on"],
                        index_col="measured_on").iloc[:, 0]
    assert meter.index.is_unique and (meter.index == meter.index.floor("15min")).all()
    days = weather_days(irr)
    eligible = days.loc[days.coverage >= .8, "day"]
    power = power.where(power >= 0)
    power = power.loc[(power.index.hour >= 8) & (power.index.hour < 16)
                      & power.index.normalize().isin(eligible) & (irr.reindex(power.index) > .02)]
    peer = power.median(axis=1).where(power.count(axis=1) >= 6)
    clean = power.where(power.ge(.7 * peer, axis=0))
    ref = clean.median(axis=1).where(clean.count(axis=1) >= 6)
    ratios = clean.loc["2018"].div(ref.loc["2018"], axis=0).median()
    total = power.sum(axis=1, min_count=24)
    return power, peer, ratios, total, meter


def calibrate(total, meter):
    """Choose a grid offset on common 2018 samples and learn load-dependent residual bands."""
    early = total.loc["2018"].dropna()
    early = early[early > 0]
    offsets = [-60, -30, -15, 0, 15, 30, 60]
    aligned = pd.DataFrame({k:meter.shift(freq=pd.Timedelta(minutes=k)).reindex(early.index)
                            for k in offsets}).dropna()
    differences = aligned.sub(early, axis=0).dropna()
    scores = differences.abs().median().rename("median_abs_kw")
    offset = scores.idxmin()
    actual = meter.shift(freq=pd.Timedelta(minutes=int(offset))).reindex(total.index)
    bins = pd.cut(total, [-float("inf"),150,300,450,600,float("inf")], labels=False)
    residual = actual - total
    train = pd.DataFrame({"bin":bins, "residual":residual}).loc[early.index].dropna()
    bands = train.groupby("bin").residual.quantile([.05,.5,.95]).unstack()
    bands.columns = ["low","bias","high"]
    bands["samples"] = train.groupby("bin").size()
    frame = pd.DataFrame({"meter":actual,"total":total,"residual":residual})
    for col in ["low","bias","high"]:
        frame[col] = bins.map(bands[col])
    return scores, bands, frame


def replay(events, power, peer, ratios, frame):
    """Summarize confirmed alarm windows and compare measured vs peer-restored plant totals."""
    records = []
    january = []
    for event in events.itertuples():
        times = pd.date_range(event.start, event.end, freq="15min", inclusive="left")
        d = frame.reindex(times).copy()
        d["reported"] = power[event.inverter].reindex(times)
        d["expected"] = peer.reindex(times) * ratios[event.inverter]
        d["gap"] = (d.expected - d.reported).clip(lower=0)
        valid = d[["residual","gap","low","high"]].notna().all(axis=1)
        measured_ok = d.residual.between(d.low,d.high)
        restored_ok = (d.residual-d.gap).between(d.low,d.high)
        records.append(dict(inverter=event.inverter, start=event.start, end=event.end,
            day=event.day, slots=len(d), meter_slots=int(valid.sum()),
            estimated_kwh=d.gap.sum(min_count=len(d))*.25,
            production_only=int((valid & measured_ok & ~restored_ok).sum()),
            telemetry_only=int((valid & restored_ok & ~measured_ok).sum()),
            both=int((valid & measured_ok & restored_ok).sum()),
            neither=int((valid & ~measured_ok & ~restored_ok).sum())))
        if event.inverter == "inv_19" and event.start.month == 1:
            january.append(d.assign(alarm_start=event.start))
    return pd.DataFrame(records), pd.concat(january).rename_axis("timestamp")


def cases(events, max_days=1):
    """Group same-inverter alerts on the same day or within max_days of the previous alert day."""
    ordered = events.sort_values(["inverter","start"]).copy()
    new = ordered.inverter.ne(ordered.inverter.shift()) | ordered.day.diff().dt.days.gt(max_days)
    return ordered.groupby(new.cumsum()).agg(inverter=("inverter","first"),
        first=("start","min"), last=("end","max"), affected_days=("day","nunique"),
        alerts=("start","size"), estimated_kwh=("estimated_kwh","sum"),
        slots=("slots","sum"), meter_slots=("meter_slots","sum"),
        production_only=("production_only","sum"), telemetry_only=("telemetry_only","sum"),
        both=("both","sum"), neither=("neither","sum"))
