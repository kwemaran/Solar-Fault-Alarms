"""Prepare PVDAQ site 2107 measurements for the California transfer test."""
from pathlib import Path

import pandas as pd


def quarter_hours(path, columns):
    """Require three distinct five-minute readings per quarter-hour average."""
    data = pd.read_csv(path, usecols=columns, parse_dates=["measured_on"])
    data = data.set_index("measured_on").sort_index().loc["2018":"2019"]
    if data.index.has_duplicates or (data.index != data.index.floor("5min")).any():
        raise ValueError("Expected unique timestamps on a five-minute grid")
    bins = data.resample("15min")
    return bins.mean().where(bins.count() == 3)


def load_site(folder=Path("data/california")):
    """Return individual inverter kW and plane-of-array irradiance in kW/m²."""
    power = quarter_hours(folder / "electrical.csv",
                          lambda col: col == "measured_on" or "_ac_power_" in col)
    power.columns = [name.split("_ac_power")[0] for name in power]
    assert power.shape[1] == 24
    irradiance = quarter_hours(folder / "irradiance.csv",
                               ["measured_on", "poa_irradiance_o_149574"]).iloc[:, 0] / 1000
    return power, irradiance


def weather_days(irr):
    """Learn a separate clock-time reference for each month using 2018 alone."""
    table = irr.to_frame("irr").pivot_table(index=irr.index.normalize(),
                                            columns=irr.index.time, values="irr")
    monthly = []
    for month in range(1, 13):
        values = table[table.index.month == month]
        early = values.index.year == 2018
        envelope = values[early].quantile(.95)
        envelope = envelope[envelope > .05]
        daylight = values[envelope.index]
        coverage = daylight.notna().mean(axis=1)
        ratio = daylight.sum(axis=1) / daylight.notna().mul(envelope).sum(axis=1)
        jumps = daylight.diff(axis=1).abs().mean(axis=1)
        limit = jumps[early & (coverage >= .8)].median()
        clear = (ratio >= .75) & (jumps <= limit)
        monthly.append(pd.DataFrame(dict(weather=clear.map({True:"clear", False:"cloudy"}),
                                         ratio=ratio, variability=jumps, coverage=coverage)))
    return pd.concat(monthly).sort_index().rename_axis("day").reset_index()
