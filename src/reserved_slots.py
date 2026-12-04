"""Select a severe-case reservation in 2022 and evaluate it on 2025."""
from pathlib import Path

import pandas as pd

from src.field_years import read_channel
from src.persistent import experiment

OUT = Path("results/reserved-slots")


def shortlist(severe, combined, reserved):
    """Fill unused protected slots from the combined ranking; keep each device once."""
    protected = severe[:reserved]
    return (protected + [d for d in combined if d not in protected])[:5]


def evaluate(power, year, *, repair_zero=False):
    records, workloads, _ = experiment("California", power, 2018, year, save_rankings=True,
                                       repair_zero=repair_zero)
    raw = pd.DataFrame(workloads).pivot(index="week", columns="method", values="devices")
    original = {}
    weeks, trials = [], []
    for week, row in raw.iterrows():
        severe, combined = row.severe.split(), row.combined.split()
        for n in range(6):
            selected = shortlist(severe, combined, n)
            original[week,n] = selected
            weeks.append(dict(year=year,week=week,reserved=n,selected=" ".join(selected),
                              slots=len(selected),severe_available=len(severe),
                              severe_displaced=len(set(severe)-set(selected))))
    keys = ["week","inverter","start","end","loss_pct","daylight_hours"]
    data = pd.DataFrame(records)
    paired = data[data.method=="combined"].merge(
        data.loc[data.method=="severe",keys+["ranked_after"]],on=keys,
        suffixes=("_combined","_severe"),validate="one_to_one")
    for r in paired.itertuples(index=False):
        for n in range(6):
            after = shortlist(r.ranked_after_severe.split(),r.ranked_after_combined.split(),n)
            new = (r.inverter in after and r.warning_after and not r.warning_before
                   and r.inverter not in original[r.week,n])
            trials.append(dict(year=year,week=r.week,inverter=r.inverter,start=r.start,
                               loss_pct=r.loss_pct,hours=r.daylight_hours,reserved=n,
                               new_hit=new))
    weeks, trials = pd.DataFrame(weeks), pd.DataFrame(trials)
    stats = trials.groupby("reserved").new_hit.agg(["size","sum"]).rename(
        columns={"size":"trials","sum":"hits"})
    stats["retained_hits"] = trials.pivot(index=["week","inverter","start","hours","loss_pct"],
        columns="reserved",values="new_hit").loc[lambda t:t[0]].sum()
    stats = stats.join(weeks.groupby("reserved")[["severe_displaced","severe_available","slots"]].sum())
    stats["year"] = year
    assert stats.loc[5,"severe_displaced"] == 0 and weeks.slots.le(5).all()
    return stats, weeks, trials


def main():
    OUT.mkdir(exist_ok=True)
    original = read_channel("electrical.csv",True)
    train = evaluate(original,2022)
    stats = train[0]
    # Design tolerance: displace at most 5% of original severe device-week cases.
    eligible = stats[stats.severe_displaced <= .05*stats.severe_available]
    choice = eligible.sort_values(["hits","severe_displaced"],ascending=[False,True],
                                  kind="stable").index[0]
    print("Frozen reservation:", choice, flush=True)
    latest = read_channel("2107_electrical_data_2025.csv",True).loc["2025"]
    test = evaluate(pd.concat([original.loc["2018"],latest]),2025)
    summary = pd.concat([stats,test[0]]).reset_index()
    summary["chosen"] = summary.reserved == choice
    summary.to_csv(OUT/"policy-summary.csv",index=False)
    for idx,name in [(1,"weekly-queues"),(2,"paired-trials")]:
        pd.concat([train[idx],test[idx]]).to_csv(OUT/(name+".csv"),index=False)
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
