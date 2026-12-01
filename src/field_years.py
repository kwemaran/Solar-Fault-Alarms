"""Replay site 2107 year by year with fixed thresholds and 2018 references."""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from src.alarms import alarms, fit, score
from src.california import weather_days
from src.energy import estimates
from src.evaluate import exposure, metrics
from src.inject import inject

DATA = Path("data/california")
OUT = Path("results/field-years")
RULES = {"static": (.50, 4), "neighbor": (.70, 3)}
RELEASES = [
    ("electrical.csv", "irradiance.csv"),
    ("2107_electrical_data_2024.csv", "2107_irradiance_data_2024.csv"),
    ("2107_electrical_data_2025.csv", "2107_irradiance_15m_data_2025.csv"),
]


def read_channel(name, power):
    """Normalize clocks and accept complete five-minute bins or native quarter-hour days."""
    header = pd.read_csv(DATA / name, nrows=0).columns
    cols = [c for c in header if "_ac_power_" in c] if power else [header[1]]
    d = pd.read_csv(DATA / name, usecols=[header[0], *cols], parse_dates=[header[0]])
    d = d.set_index(header[0]).sort_index()
    if header[0].startswith("utc"):
        d.index = d.index.tz_localize("UTC").tz_convert("America/Los_Angeles").tz_localize(None)
        # Ambiguous fall-back clock labels cannot be matched to naive inverter timestamps.
        d = d.loc[~d.index.duplicated(keep=False)]
    assert d.index.is_unique
    if power:
        d.columns = [c.split("_ac_power")[0] for c in d]
        assert len(cols) == 24
    daily_off_grid = (d.index.minute % 15 != 0)
    native = pd.Series(daily_off_grid, index=d.index).groupby(d.index.normalize()).any()
    bins = d.resample("15min")
    result = bins.mean().where(bins.count() == 3)
    # Only later releases can contain native 15-minute observations.
    if name.endswith("_2025.csv") or name.endswith("_2024.csv"):
        observed = d.loc[d.index.normalize().isin(native.index[~native])]
        result.loc[observed.index] = observed
    return result


def review_sample(raw):
    """Draw a reproducible sample of 2025 inverter-days for blinded operator review."""
    keys = ["inverter", "day"]
    days = raw.groupby(keys).agg(weather=("weather", "first"), slots=("timestamp", "size"))
    for method, (threshold, n) in RULES.items():
        flagged = alarms(raw, method, threshold, n).groupby(keys).size()
        days[method] = flagged.reindex(days.index, fill_value=0) > 0
    selected = []
    for _, group in days.reset_index().groupby(["static", "neighbor"]):
        sample = group.sample(min(25, len(group)), random_state=42).copy()
        sample["stratum_days"] = len(group)
        sample["selection_probability"] = len(sample) / len(group)
        selected.append(sample)
    key = pd.concat(selected).sample(frac=1, random_state=21).reset_index(drop=True)
    key.index.name = "review_id"
    key.to_csv(OUT / "review-sampling-key.csv")
    form = key[["inverter", "day", "weather", "slots"]].copy()
    for field in ["operator_disposition", "work_order", "onset", "restored", "notes"]:
        form[field] = ""
    form.to_csv(OUT / "operator-review.csv")


def replay():
    """Save annual coverage, paired fault outcomes, workload and energy error."""
    OUT.mkdir(exist_ok=True)
    powers, lights = [], []
    for elec, weather in RELEASES:
        powers.append(read_channel(elec, True))
        lights.append(read_channel(weather, False))
    # Original releases take precedence; extensions fill holes without duplicating readings.
    power = powers[0].combine_first(powers[1]).combine_first(powers[2])
    irr = lights[0].combine_first(lights[1]).combine_first(lights[2]).iloc[:, 0] / 1000
    days = weather_days(irr)
    coverage, records, outcomes, losses = [], [], [], []
    for year in range(2018, 2026):
        p = power.loc[str(year)]
        w = days[days.day.dt.year == year]
        labels = w[w.coverage >= .8][["day", "weather"]]
        d = p.rename_axis(index="timestamp", columns="inverter").stack().rename("ac").reset_index()
        d = d.join(irr.rename("irr"), on="timestamp")
        d["day"] = d.timestamp.dt.normalize()
        d = d.merge(labels, on="day")
        d = d[d.timestamp.dt.hour.between(8, 15) & (d.irr > .02) & (d.ac >= 0)].copy()
        group = d.groupby("timestamp").ac
        d["median_kw"] = group.transform("median")
        d = d[(group.transform("count") >= 6) & (d.median_kw > 0)].copy()
        d["plant"] = 2107
        d["period"] = "tune" if year == 2018 else "test"
        clean = d[d.ac >= .7*d.median_kw]
        clean = clean[clean.groupby("timestamp").ac.transform("count") >= 6]
        coverage.append(dict(year=year, modeled_days=d.day.nunique(), eligible_readings=len(d),
                             observed_inverter_days=exposure(d), screened_readings=len(clean)))
        if year == 2018:
            model = fit(clean)
            continue
        if d.empty:
            continue
        raw = score(d.assign(observed=d.ac), model)
        if year == 2025:
            review_sample(raw)
        changed, truth = inject(clean.sort_values(["inverter", "timestamp"]), seed=42)
        if truth.empty:
            raise ValueError(f"No eligible injections in {year}")
        # Put the same injected faults into original, unscreened peer telemetry.
        modified = d.copy()
        modified["observed"] = changed.observed.reindex(d.index).fillna(d.ac)
        injected = score(modified, model)
        energy = estimates(injected, truth)
        losses.append(energy.assign(year=year))
        for method, (threshold, n) in RULES.items():
            before = alarms(raw, method, threshold, n)
            after = alarms(injected, method, threshold, n)
            for f in truth.itertuples():
                def overlaps(events):
                    return ((events.inverter == f.inverter) & (events.start < f.end)
                            & (events.end > f.start)).any()
                outcomes.append(dict(year=year, method=method, inverter=f.inverter,
                    start=f.start, end=f.end, weather=f.weather, kind=f.kind, true_kwh=f.true_kwh,
                    original_alarm=overlaps(before), injected_alarm=overlaps(after)))
            for sky, rows in raw.groupby("weather"):
                relevant = truth[truth.weather == sky]
                events = before[before.weather == sky]
                m = metrics(after[after.weather == sky], relevant, exposure(rows))
                records.append(dict(year=year, method=method, weather=sky,
                    inverter_days=exposure(rows), original_events=len(events),
                    events_per_100=100*len(events)/exposure(rows), faults=len(relevant),
                    caught=m["detected"], median_delay_min=m["median_delay_min"]))
    annual = pd.DataFrame(records)
    cloudy = annual[annual.weather == "cloudy"]
    ax = cloudy.pivot(index="year", columns="method", values="events_per_100").plot(marker="o")
    ax.set(title="Cloudy-day alarms on original California readings",
           ylabel="Events per 100 monitored inverter-days", xlabel="Test year", ylim=(0, None))
    ax.figure.tight_layout()
    ax.figure.savefig("figures/field-years.png")
    plt.close(ax.figure)
    for name, table in [("coverage",pd.DataFrame(coverage)), ("annual",pd.DataFrame(records)),
                        ("paired-faults",pd.DataFrame(outcomes)), ("energy",pd.concat(losses))]:
        table.to_csv(OUT / (name+".csv"), index=False)


if __name__ == "__main__":
    replay()
