"""Paired weekly top-five experiment on small losses at two sites."""
from pathlib import Path

import numpy as np
import pandas as pd

from src.field_years import read_channel
from src.pilot_examples import maui

OUT = Path("results/persistent")
SLOTS = 32  # 08:00 to 16:00, quarter-hour starts


def fit(reference):
    """Select up to three peers by median relative prediction error on the first half."""
    train = reference[reference.index.month <= 6]
    models = {}
    for device in train:
        candidates = []
        for peer in train.columns.drop(device):
            ratio = train[device].div(train[peer].where(train[peer] > 0))
            ratio = ratio.where(ratio > 0)
            scale = ratio.groupby(train.index.hour).median()
            if ratio.count() < 300 or len(scale.dropna()) != 8:
                continue
            error = ratio.div(train.index.to_series().dt.hour.map(scale)).sub(1).abs().median()
            candidates.append((error,peer,scale))
        if len(candidates) >= 3:
            models[device] = sorted(candidates,key=lambda c:c[0])[:3]
    return models


def ratios(power, models):
    """Predict from at least two other devices using hour-specific reference ratios."""
    out = {}
    for device, peers in models.items():
        predictions = pd.concat([power[peer]*power.index.to_series().dt.hour.map(scale)
                                 for _,peer,scale in peers],axis=1)
        expected = predictions.median(axis=1).where(predictions.count(axis=1) >= 2)
        out[device] = power[device].div(expected.where(expected > 0))
    return pd.DataFrame(out)


def flags(ratio, limit):
    """Confirm three low bins or an eight-bin average deficit exceeding calibrated variation."""
    severe = ratio.lt(.70).rolling(3).sum().eq(3)
    average = ratio.rolling(8).mean()
    mild = average.lt(limit,axis="columns")
    return {"severe":severe, "combined":severe | mild}


def queue(ratio, alarm):
    """Rank one case per device per week by relative deficit-hours during active bins."""
    deficit = (1-ratio).clip(lower=0,upper=1)
    scores = deficit.where(alarm).sum(min_count=1)*.25
    return scores.dropna().sort_values(ascending=False,kind="stable").head(5).index.tolist()


def calibration_limits(calibration):
    """Audit disabled mild-loss thresholds and propose repairs from positive reference runs."""
    windows = calibration.rolling(8).mean()
    positive = calibration.where(calibration.gt(0)).rolling(8).mean()
    audit = pd.DataFrame({
        "original_limit": windows.quantile(.05).clip(upper=.96),
        "positive_windows": positive.count(),
        "positive_days": positive.groupby(positive.index.normalize()).count().gt(0).sum(),
    })
    eligible = audit.original_limit.eq(0) & audit.positive_windows.ge(100) & audit.positive_days.ge(20)
    audit["candidate_limit"] = audit.original_limit.where(~eligible, positive.quantile(.05).clip(upper=.96))
    return audit


def experiment(site, power, train_year, year, *, save_rankings=False, repair_zero=False):
    rng = np.random.default_rng(20261204)
    power = power.where(power >= 0)
    daytime = power.between_time("08:00","15:45")
    models = fit(daytime.loc[str(train_year)])
    calibration = ratios(daytime.loc[str(train_year)],models)
    calibration = calibration[calibration.index.month >= 7].asfreq("15min")
    # A 4% minimum deficit, or a more extreme threshold for noisier devices.
    diagnostic = calibration_limits(calibration)
    limit = diagnostic["candidate_limit" if repair_zero else "original_limit"]
    models = {d:p for d,p in models.items() if pd.notna(limit[d])}
    limit = limit[list(models)]
    records, workloads, peer_rows = [], [], []
    for d, peers in models.items():
        for error, peer, _ in peers:
            peer_rows.append(dict(site=site,inverter=d,peer=peer,training_error=error,limit=limit[d]))
    for week, obs in daytime.loc[str(year)].groupby(pd.Grouper(freq="W-SUN")):
        dates = pd.date_range(week-pd.Timedelta(days=6)+pd.Timedelta(hours=8),
                              week+pd.Timedelta(hours=15,minutes=45),freq="15min")
        if dates[0].year != year or dates[-1].year != year:
            continue
        w = obs.reindex(dates)
        original = ratios(w,models)
        before = flags(original,limit)
        queues = {m:queue(original,a) for m,a in before.items()}
        for method,q in queues.items():
            workloads.append(dict(site=site,week=week,method=method,cases=len(q),devices=" ".join(q)))
        # One independent counterfactual per severity-duration combination each week.
        for dayspan, bins in [(1,8),(1,24),(3,96)]:
            candidates = []
            lit = original.between_time("08:00","15:45")
            for device in models:
                valid = lit[device].gt(0) & lit[device].notna()
                if dayspan == 3:
                    valid_ends = valid.rolling(bins).sum().ge(.9*bins)
                    valid_ends &= (lit.index.hour==15) & (lit.index.minute==45)
                else:
                    valid_ends = valid.rolling(bins).sum().eq(bins) & ((np.arange(len(lit))%SLOTS)>=bins-1)
                for end in np.flatnonzero(valid_ends):
                    candidates.append((device,end))
            if not candidates:
                continue
            device, end = candidates[rng.integers(len(candidates))]
            t0, t1 = lit.index[end-bins+1], lit.index[end]+pd.Timedelta(minutes=15)
            active = (w.index>=t0) & (w.index<t1)
            for loss in [.05,.10,.15]:
                changed = w.copy()
                changed.loc[active,device] *= 1-loss
                injected = ratios(changed,models)
                for method, alarm in flags(injected,limit).items():
                    q = queue(injected,alarm)
                    times = w.index[active & alarm[device]]
                    base_times = w.index[active & before[method][device]]
                    hit = device in q and len(times)>0
                    records.append(dict(site=site,week=week,inverter=device,start=t0,end=t1,
                        loss_pct=int(100*loss),daylight_hours=bins/4,method=method,
                        in_queue_before=device in queues[method],in_queue_after=device in q,
                        warning_before=len(base_times)>0,warning_after=len(times)>0,
                        incremental_hit=bool(hit and device not in queues[method] and len(base_times)==0),
                        displaced=" ".join(sorted(set(queues[method])-set(q))),
                        warning_delay_min=(times[0]+pd.Timedelta(minutes=15)-t0).total_seconds()/60 if len(times) else np.nan))
                    if save_rankings:
                        records[-1]["ranked_after"] = " ".join(q)
    return records, workloads, peer_rows


def main():
    OUT.mkdir(exist_ok=True)
    ca = read_channel("electrical.csv",True)
    hi = maui("2020","2021")
    outputs = [experiment("California",ca,2018,2022),experiment("Maui",hi,2020,2021)]
    tables = []
    for idx,name in enumerate(["paired-trials","original-queues","peer-calibration"]):
        table = pd.DataFrame([row for output in outputs for row in output[idx]])
        table.to_csv(OUT/(name+".csv"),index=False)
        tables.append(table)
    summary = tables[0].groupby(["site","method","loss_pct"]).agg(
        trials=("incremental_hit","size"),incremental_hits=("incremental_hit","sum"),
        active_warnings=("warning_after","sum"))
    summary.to_csv(OUT/"summary.csv")
    print(summary.to_string())


if __name__ == "__main__":
    main()
