"""Read both plants and audit the original quarter-hour grid."""
from pathlib import Path

import pandas as pd


def load(data=Path("data")):
    """Return daytime readings, weather, plant audits and per-inverter counts."""
    frames, weather, audits = [], [], []
    for plant in (1, 2):
        g = pd.read_csv(data / f"Plant_{plant}_Generation_Data.csv")
        w = pd.read_csv(data / f"Plant_{plant}_Weather_Sensor_Data.csv")
        iso = "%Y-%m-%d %H:%M:%S"
        fmt = "%d-%m-%Y %H:%M" if plant == 1 else iso
        g["timestamp"] = pd.to_datetime(g.DATE_TIME, format=fmt)
        w["timestamp"] = pd.to_datetime(w.DATE_TIME, format=iso)
        g = g.rename(columns={"SOURCE_KEY": "inverter", "AC_POWER": "ac"})
        w = w.rename(columns={"IRRADIATION": "irr", "MODULE_TEMPERATURE": "temp"})
        assert not g.duplicated(["inverter", "timestamp"]).any()
        assert not w.timestamp.duplicated().any()
        grid = pd.date_range(g.timestamp.min(), g.timestamp.max(), freq="15min")
        positive = g[g.ac > 0]
        merged = g.merge(w[["timestamp", "irr", "temp"]], on="timestamp", how="left",
                         validate="many_to_one")
        audits.append(dict(plant=plant, inverters=g.inverter.nunique(), rows=len(g),
                           missing_slots=len(grid)*g.inverter.nunique()-len(g),
                           whole_plant_missing=len(grid.difference(g.timestamp)),
                           weather_missing=len(grid.difference(w.timestamp)),
                           dc_ac=(positive.DC_POWER/positive.ac).median()))
        merged["plant"] = w["plant"] = plant
        weather.append(w[["plant", "timestamp", "irr"]])
        frames.append(merged.loc[merged.irr > .02,
                                 ["plant", "timestamp", "inverter", "ac", "irr", "temp"]])
    x = pd.concat(frames, ignore_index=True).sort_values(["plant", "inverter", "timestamp"])
    x["day"] = x.timestamp.dt.normalize()
    peers = x.groupby(["plant", "timestamp"]).ac
    med = peers.transform("median")
    x["suspect"] = (peers.transform("count") >= 6) & (med > 50) & (x.ac < .7*med)
    counts = x.groupby(["plant", "inverter"]).suspect.sum().rename("suspect_readings")
    return x, pd.concat(weather, ignore_index=True), pd.DataFrame(audits), counts
