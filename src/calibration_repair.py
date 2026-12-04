"""Compare a targeted calibration repair against the published severe-first replay."""
from pathlib import Path

import pandas as pd

from src.field_years import read_channel
from src.persistent import calibration_limits, fit, ratios
from src.reserved_slots import evaluate

OUT = Path("results/calibration-repair")
BASE = Path("results/reserved-slots")


def main():
    OUT.mkdir(exist_ok=True)
    original = read_channel("electrical.csv",True)
    early = original.loc["2018"].between_time("08:00","15:45")
    r = ratios(early.where(early >= 0),fit(early.where(early >= 0)))
    r = r[r.index.month >= 7].asfreq("15min")
    audit = calibration_limits(r)
    audit.to_csv(OUT/"device-calibration.csv",index_label="inverter")
    latest = read_channel("2107_electrical_data_2025.csv",True).loc["2025"]
    base = pd.read_csv(BASE/"paired-trials.csv",parse_dates=["week","start"]).query("reserved == 5")
    old_weeks = pd.read_csv(BASE/"weekly-queues.csv",parse_dates=["week"]).query("reserved == 5")
    summary, paired_rows, weekly_rows = [], [], []
    for year,power in [(2022,original),(2025,pd.concat([early,latest]))]:
        _, weeks, trials = evaluate(power,year,repair_zero=True)
        keys = ["year","week","inverter","start","loss_pct","hours"]
        a = base[base.year==year][keys+["new_hit"]]
        b = trials[trials.reserved==5][keys+["new_hit"]]
        pairs = a.merge(b,on=keys,validate="one_to_one",suffixes=("_original","_repair"))
        assert len(pairs)==len(a)==len(b)
        paired_rows.append(pairs)
        cols = ["year","week","selected","slots"]
        w = old_weeks[old_weeks.year==year][cols].merge(weeks[weeks.reserved==5][cols],
            on=["year","week"],validate="one_to_one",suffixes=("_original","_repair"))
        for arm in ["original","repair"]:
            w["devices_"+arm] = w["selected_"+arm].fillna("").str.split().apply(set)
        w["added_entries"] = [len(b-a) for a,b in zip(w.devices_original,w.devices_repair)]
        w["removed_entries"] = [len(a-b) for a,b in zip(w.devices_original,w.devices_repair)]
        weekly_rows.append(w.drop(columns=["devices_original","devices_repair"]))
        summary.append(dict(year=year,trials=len(pairs),original_hits=pairs.new_hit_original.sum(),
            repaired_hits=pairs.new_hit_repair.sum(),gained=(~pairs.new_hit_original & pairs.new_hit_repair).sum(),
            lost=(pairs.new_hit_original & ~pairs.new_hit_repair).sum(),
            original_places=w.slots_original.sum(),repaired_places=w.slots_repair.sum(),
            added_entries=w.added_entries.sum(),removed_entries=w.removed_entries.sum()))
    for name,table in [("summary",pd.DataFrame(summary)),("trials",pd.concat(paired_rows)),
                       ("weeks",pd.concat(weekly_rows))]:
        table.to_csv(OUT/(name+".csv"),index=False)
    print(pd.DataFrame(summary).to_string(index=False))


if __name__ == "__main__":
    main()
