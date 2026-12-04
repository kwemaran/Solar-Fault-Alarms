"""Prepare two public Jan–Feb 2020 site exports and audit February."""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from src.field_years import read_channel
from src.pilot import audit


def maui(start="2020-01", end_date="2020-02"):
    """Sum complete quarter hours of three consecutive five-minute energy samples."""
    channels = {}
    for number in range(1,12):
        path = Path(f"data/hawaii/2105_inv{number:02d}_data.csv")
        energy = pd.read_csv(path, usecols=lambda c: c=="measured_on" or "_(kwh)_" in c,
                             index_col="measured_on", parse_dates=True).sort_index().iloc[:,0]
        energy = energy.loc[start:end_date]
        assert energy.index.is_unique
        valid = energy.where(energy.index.to_series().diff().eq(pd.Timedelta(minutes=5)) & energy.ge(0))
        # Restrict to bins having three end-of-slot stamps at :04/:09/:14 or :05/:10/:15.
        end = valid.index.ceil("5min")
        valid.index = end - pd.Timedelta(minutes=5)
        valid = valid[~valid.index.duplicated(keep=False)]
        bins = valid.resample("15min")
        channels[f"inv_{number:02d}"] = (bins.sum(min_count=3)*4).where(bins.count()==3)
    return pd.DataFrame(channels)


def run():
    california = read_channel("electrical.csv",True).loc["2020-01":"2020-02"]
    for site, power in [("california",california),("maui",maui())]:
        export = Path(f"data/{site}-pilot.csv")
        tidy = power.rename_axis(index="timestamp",columns="inverter").stack().rename("ac_kw")
        tidy.to_csv(export)
        cases, events, quality, evidence = audit(export,pd.Timestamp("2020-02-01"),pd.Timestamp("2020-03-01"),
                                                site_kw=110.0 if site=="maui" else None)
        out = Path("results/pilot") / site
        out.mkdir(parents=True,exist_ok=True)
        for name,table in [("cases",cases),("events",events),("coverage",quality)]:
            table.to_csv(out / (name+".csv"))
        evidence.to_csv(out / "evidence.csv",index=False)
        top = cases.index[0]
        first = evidence[evidence.case_id == top].timestamp.min().normalize()
        device = cases.loc[top,"inverter"]
        day = power.loc[str(first.date())].between_time("08:00","15:45")
        scale = quality["uncorroborated_channel_scale"] if site=="maui" else quality.scale_kw
        scaled = day.div(scale, axis=1)
        reference = scaled.median(axis=1).where(scaled.count(axis=1)>=6)*scale[device]
        unit = "channel / January median" if site=="maui" else "kW"
        divisor = scale[device] if site=="maui" else 1
        ax = (day[device]/divisor).plot(label="Reported output")
        (reference/divisor).plot(ax=ax,label="Peer estimate")
        ax.axvspan(cases.loc[top,"onset"],events.loc[events.case_id == top,"end"].iloc[0],
                   alpha=.15,label="First low run")
        ax.set(title=f"{site.title()} · {device} · {first.date()}",ylabel=unit)
        ax.legend()
        ax.figure.tight_layout()
        ax.figure.savefig(out / "first-case.png")
        plt.close(ax.figure)
        print(site, len(tidy), len(events), len(cases), quality.scored_slots.sum())
        print(cases.head(2).to_string())


if __name__ == "__main__":
    run()
