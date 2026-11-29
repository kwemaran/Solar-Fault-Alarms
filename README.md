# Can neighboring solar inverters distinguish clouds from equipment faults?

On cloudy days in the test period, the fixed-threshold alarm produced about 133 false alarms per 100 inverter-days, while the neighbor-comparison alarm produced none. Both alarms caught all 24 simulated faults on cloudy days.

The zero needs a caveat. Before injecting faults, I removed readings where an inverter was already far below its neighbors, which is exactly what the neighbor alarm looks for. That made its job easier, so the zero applies to this experiment, not to real plants. When I ran the neighbor alarm on the original, unfiltered data, it flagged several hundred 15-minute intervals. Some may be real faults, but each would still need an operator to review it.

![False alarms by weather and detector](figures/false-alarms.png)

| Alarm | Test weather | Detected / injected | Missed | False events | Inverter-days | False per 100 | Median delay |
|---|---|---:|---:|---:|---:|---:|---:|
| Static | Clear | 22 / 24 | 2 | 18 | 88 | 20.5 | 45 min |
| Neighbor | Clear | 23 / 24 | 1 | 0 | 88 | 0 | 30 min |
| Static | Cloudy | 24 / 24 | 0 | 880 | 660 | 133.3 | 45 min |
| Neighbor | Cloudy | 24 / 24 | 0 | 0 | 660 | 0 | 30 min |

An inverter-day is one device observed on one date. A device can raise multiple alarms in a day. Delay covers detected faults only. [Full event metrics](results/test-results.csv) · [Walk through the notebook](notebooks/analysis.ipynb)

# Solar Fault Alarms: Telling Inverter Faults from Cloudy Days

**Can neighboring solar inverters distinguish clouds from equipment faults?**

Solar plants raise alarms when an inverter seems to be underperforming. Simple alarms use a fixed power threshold, which can fire constantly on cloudy days. This project tests whether comparing each inverter to its neighbors at the same plant works better. Clouds affect every inverter at once, but a real fault usually affects only one.

I used about a month of public data from two solar plants in India. I injected simulated faults, so I knew exactly where the real problems were, and compared a fixed-threshold alarm with a neighbor-comparison alarm on clear and cloudy days.

## Results

| Alarm | Test weather | Detected / injected | Missed | False events | Inverter-days | False per 100 | Median delay |
|---|---|---|---|---|---|---|---|
| Static | Clear | 22 / 24 | 2 | 18 | 88 | 20.5 | 45 min |
| Neighbor | Clear | 23 / 24 | 1 | 0 | 88 | 0 | 30 min |
| Static | Cloudy | 24 / 24 | 0 | 880 | 660 | 133.3 | 45 min |
| Neighbor | Cloudy | 24 / 24 | 0 | 0 | 660 | 0 | 30 min |

An inverter-day is one device observed on one date. A device can raise multiple alarms in a day. Delay covers detected faults only.

On cloudy test days, the fixed-threshold alarm produced about 133 false alarms per 100 inverter-days, while the neighbor-comparison alarm produced none. Both caught all 24 simulated faults. On the four clear test days, the fixed-threshold alarm produced 18 false alarms and missed 2 of 24 faults, while the neighbor alarm produced none and missed 1. The neighbor alarm also confirmed faults sooner (median 30 vs. 45 minutes), mainly because it needs three low readings instead of four.

The zero needs a caveat. Before injecting faults, I removed readings where an inverter was already far below its neighbors, which is exactly what the neighbor alarm looks for. That made its job easier, so the zero applies to this experiment, not to real plants.

On the original, unfiltered data, the fixed-threshold alarm flagged 1,591 events and the neighbor alarm flagged 355. The neighbor alarm cut the number of alerts an operator would need to review by about 78%, but 355 is still a lot to check by hand.

## How the comparison works

- **Data preparation.** I matched each inverter's AC power readings to its plant's weather sensor by timestamp. Plant 1 records dates day-first, so it needed different parsing. Its DC power is about 10 times its AC power (median ratio 10.22, versus 1.02 at Plant 2), which suggests a units error in the DC column, so I used AC power throughout. When a 15-minute reading is missing, any alarm in progress resets.
- **Clear vs. cloudy days.** Using the early days only, I built a "clear-sky" curve from the highest irradiation seen at each time of day. I then labeled each day by how much sunlight it received compared with that curve and how much the sunlight jumped between readings. After dropping days with too many missing readings, this left 17 clear and 50 cloudy plant-days. ([Weather split](https://github.com/kwemaran/Solar-Fault-Alarms/blob/main/figures/day-classification.png))
- **Clean baseline.** The original data is kept unchanged. For the simulation only, I set aside readings where an inverter was unusually weak compared with others that were producing power. Both alarms run during the same daytime hours, and the neighbor alarm only runs when enough other inverters are reporting.
- **Simulated faults.** I added full outages and partial power drops to stretches of data with no gaps. Because I kept the original readings, I know exactly how much energy each fault removed. ([Answer key](https://github.com/kwemaran/Solar-Fault-Alarms/blob/main/results/fault-answer-key.csv))
- **Tuning.** Using early data only, I measured each inverter's peak output, its usual ratio to its neighbors, and how its power tracks sunlight. I tuned both alarms to catch at least 90% of early faults with the fewest false alarms. The fixed-threshold alarm fires when output stays below half the inverter's peak for four readings (one hour). The neighbor alarm fires when output stays below 70% of what its neighbors predict for three readings (45 minutes).
- **Testing.** I locked those settings and tested on the later days. An alarm counts as catching a fault if the two overlap in time. An alarm starts at the reading that confirms it. If an alarm was already active when a fault began, I counted that as an immediate detection. ([Example fault](https://github.com/kwemaran/Solar-Fault-Alarms/blob/main/figures/example-fault.png))
- **Lost energy.** For each test fault, I estimated lost energy as expected power minus measured power over the fault window. I treated each AC reading as average kW over 15 minutes, so multiplying by 0.25 hours gives kWh.

## Estimating lost energy

| Method for expected power | Median error, clear days | Median error, cloudy days |
|---|---|---|
| Neighbor median × inverter's usual ratio | 2.89% | 3.36% |
| Straight-line fit from sunlight, per inverter | 4.44% | 7.92% |

Using neighbors to estimate lost energy was more accurate than using sunlight alone, especially on cloudy days, when the sunlight-based error almost doubled. Both methods were less accurate on cloudy days. This test assumes the exact start and end of each fault are known, which is rarely true in practice. ([Estimated vs. true energy](https://github.com/kwemaran/Solar-Fault-Alarms/blob/main/figures/energy.png))

## Possible real faults in the original data

On the original data, one example stands out. At Plant 2, inverter WcxssY2VbP4hApt triggered a neighbor alarm at 09:30 on May 22 that stayed active for the rest of the day. This and the other flags are possible faults, not confirmed ones, since I don't have maintenance records. ([Example beside plant median](https://github.com/kwemaran/Solar-Fault-Alarms/blob/main/figures/possible-fault.png) · [All original alarm intervals](https://github.com/kwemaran/Solar-Fault-Alarms/blob/main/results/original-alarms.csv))

## Limitations

- **The faults are simulated.** Real faults can develop gradually, come and go, or look like weather. These results show how the alarms handle clean, artificial faults, not how they would perform at a real plant.
- **The clean baseline favors the neighbor alarm.** Removing readings that were already far below their neighbors also removed the cases most likely to trigger false neighbor alarms. That's why the neighbor alarm's zero false alarms applies to this experiment only.
- **The raw-data flags are unverified.** Without maintenance records, I can't tell which of the 355 neighbor alarms on the original data are real faults and which are noise.
- **Already-active alarms count as detections.** If an alarm was already firing when a fault began, I counted it as an immediate catch. This favors the fixed-threshold alarm on cloudy days, when it may already be firing because of clouds.
- **The sample is small.** The data covers about a month at two plants in India. There were only four clear test days, all at Plant 1, so the clear-day results rest on very little data. Weather and plant effects are also mixed together, and faults injected on the same day share the same conditions, so they aren't fully independent tests.
- **The weather labels are approximate.** I labeled whole days as clear or cloudy using each plant's own sunlight readings, not a standard clear-sky model. Each plant has only one weather sensor, so a small passing cloud over part of a plant isn't captured.
- **The neighbor median includes the inverter being checked.** This slightly pulls the reference toward the faulty inverter, making the alarm a bit less sensitive.
- **The neighbor alarm can miss plant-wide problems.** If many inverters drop at once, for example from a grid outage, curtailment, or a shared equipment failure, the median drops too and the alarm may stay silent. The simulation didn't include such events.
- **Partial days and gaps.** Partial days count toward the total monitored time, and missing readings restart an alarm's count, which can hide or delay faults.
- **The lost-energy estimate assumes stable behavior.** It assumes each inverter keeps the same relationship to its neighbors and to sunlight as in the early days. Soiling, degradation, or seasonal changes would make it less accurate over longer periods.

## Next steps

- Review a sample of the 355 neighbor alarms on the original data and sort them into likely real faults versus noise.
- Rerun the experiment without the clean-baseline step to measure how much it helped the neighbor alarm.
- Exclude the inverter being checked from its own neighbor median.
- Test on longer datasets with independently labeled healthy periods, technician-confirmed faults, multiple seasons, and curtailment logs. The DOE's [PVDAQ public datasets](https://data.openei.org/submissions/4568) are a candidate. Before comparing alarms, check each site's metadata for synchronized per-inverter AC power and irradiation readings.

## Reproduce

Download the four CSV files using the [data guide](https://github.com/kwemaran/Solar-Fault-Alarms/blob/main/data/README.md). Then, using Python 3.12, open a terminal in the project folder and run:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m notebook notebooks/analysis.ipynb
```

In the notebook, choose **Kernel → Restart Kernel and Run All Cells**. The notebook generates all figures and result files, and it uses a fixed random seed for the simulated faults, so the results are reproducible.

## License

The project code is released under the MIT License. The original data belongs to its publisher; download it from the source linked in the data guide.
