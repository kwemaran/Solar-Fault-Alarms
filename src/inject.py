"""Create reproducible, non-overlapping synthetic faults."""
import numpy as np
import pandas as pd


def inject(clean, seed=42):
    """Balance types within each weather/period and favor less-used inverters."""
    rng = np.random.default_rng(seed)
    x = clean.copy()
    x["observed"] = x.ac
    events = []
    counts = {}
    for (period, sky), group in x.groupby(["period", "weather"]):
        candidates = list(group.groupby(["plant", "day", "inverter"]))
        used = set()
        for i in range(24):
            kind = "A" if i % 2 == 0 else "B"
            length = rng.integers(4, 17) if kind == "A" else rng.integers(8, 25)
            order = sorted(rng.permutation(len(candidates)),
                           key=lambda j: counts.get(candidates[j][0][2], 0))
            for j in order:
                (plant, day, inverter), d = candidates[j]
                if (day, inverter) in used:
                    continue
                # Require a continuous window of measured healthy power.
                times = d.timestamp
                valid = times.sub(times.shift(length-1)).eq(pd.Timedelta(minutes=15*(length-1)))
                ends = np.flatnonzero(valid)
                if not len(ends):
                    continue
                end = rng.choice(ends)
                block = d.iloc[end-length+1:end+1]
                factor = 0 if kind == "A" else rng.uniform(.4, .7)
                x.loc[block.index, "observed"] = block.ac * factor
                events.append(dict(plant=plant, day=day, inverter=inverter, weather=sky,
                                   period=period, kind=kind, start=block.timestamp.iloc[0],
                                   end=block.timestamp.iloc[-1]+pd.Timedelta(minutes=15),
                                   retained=factor, true_kwh=block.ac.sum()*(1-factor)*.25))
                used.add((day, inverter))
                counts[inverter] = counts.get(inverter, 0)+1
                break
    return x, pd.DataFrame(events)
