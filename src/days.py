"""Classify weather once per plant-day, independently of power production."""
import pandas as pd
import matplotlib.pyplot as plt


def classify(weather):
    """Fit a reference curve on early days and score matched daylight slots."""
    rows = []
    for plant, w in weather.groupby("plant"):
        matrix = w.pivot_table(index=w.timestamp.dt.normalize(),
                               columns=w.timestamp.dt.time, values="irr")
        split = len(matrix)//2
        envelope = matrix.iloc[:split].quantile(.95)
        slots = envelope[envelope > .05]
        values = matrix[slots.index]
        ratio = values.sum(axis=1) / values.notna().mul(slots).sum(axis=1)
        jumps = values.diff(axis=1).abs().mean(axis=1)
        # Ignore incomplete days if too little daylight was observed.
        complete = values.notna().mean(axis=1) >= .8
        clear = (ratio >= .75) & (jumps <= jumps.iloc[:split][complete.iloc[:split]].median())
        days = pd.DataFrame(dict(plant=plant, ratio=ratio, variability=jumps,
                                 weather=clear.map({True:"clear", False:"cloudy"})))
        days["period"] = "test"
        days.iloc[:split, days.columns.get_loc("period")] = "tune"
        rows.append(days[complete].rename_axis("day").reset_index())
    return pd.concat(rows, ignore_index=True)


def plot_days(days):
    """Show weather groups and plant identity."""
    fig, ax = plt.subplots()
    for (plant, sky), d in days.groupby(["plant", "weather"]):
        ax.scatter(d.ratio, d.variability, label=f"Plant {plant}, {sky}",
                   marker="o" if plant == 1 else "^", color={"clear":"orange","cloudy":"steelblue"}[sky])
    ax.set(xlabel="Irradiation / reference envelope", ylabel="Mean absolute quarter-hour change")
    ax.legend()
    fig.tight_layout()
    fig.savefig("figures/day-classification.png")
    return fig
