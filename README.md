# Can neighboring solar inverters distinguish clouds from equipment faults?

On held-out cloudy days, a fixed power threshold raised **133.3 false alarms per 100 monitored inverter-days**. Comparing each inverter with its plant median raised **zero** on the screened baseline. Both caught all 24 simulated cloudy-day faults. The baseline screen itself removes large peer deviations, so the zero is specific to this experiment. On the original measurements, the neighbor rule flagged hundreds of intervals that would require operator review.

![False alarms by weather and detector](figures/false-alarms.png)

| Alarm | Test weather | Detected / injected | Missed | False events | Inverter-days | False per 100 | Median delay |
|---|---|---:|---:|---:|---:|---:|---:|
| Static | Clear | 22 / 24 | 2 | 18 | 88 | 20.5 | 45 min |
| Neighbor | Clear | 23 / 24 | 1 | 0 | 88 | 0 | 30 min |
| Static | Cloudy | 24 / 24 | 0 | 880 | 660 | 133.3 | 45 min |
| Neighbor | Cloudy | 24 / 24 | 0 | 0 | 660 | 0 | 30 min |

An inverter-day is one device observed on one date. A device can raise multiple alarms in a day. Delay covers detected faults only. [Full event metrics](results/test-results.csv) · [Walk through the notebook](notebooks/analysis.ipynb)

## How the comparison works

- Join inverter AC readings to the plant weather sensor by exact timestamp. Plant 1 generation uses day-first dates. Its median positive-output DC/AC ratio is 10.22, compared with 1.02 at Plant 2. Missing quarter hours break alarm runs.
- Fit each plant’s high-percentile irradiation curve on the early days. Classify weather using daily irradiation relative to that curve and average consecutive-slot variation. The coverage rule retained 17 clear and 50 cloudy plant-days. [Weather split](figures/day-classification.png)
- Keep original observations. For the simulation, screen unusually weak readings against producing peers, restrict both alarms to the same daytime window, and require sufficient peers.
- Inject full outages and partial reductions into continuous measured windows. Preserve the original AC power to calculate exactly how much energy was removed. [Answer key](results/fault-answer-key.csv)
- Fit each inverter’s peak, typical ratio to peers and irradiation-to-power line on early data. Tune both alarms to catch at least 90% of early faults with the fewest unmatched alarms. The selected static rule used half the observed peak for four readings. The peer rule used 70% of expected output for three readings.
- Freeze settings and count overlapping events on later days. An alarm starts at the confirming reading. An alarm already active at fault onset counts as immediate detection under the overlap definition. [Example fault](figures/example-fault.png)
- Estimate loss over each known test fault window from expected minus measured power. Treat AC readings as interval-average kW and multiply by a quarter hour to obtain kWh.

## Energy and possible faults

| Expected power model | Clear median absolute percentage error | Cloudy median absolute percentage error |
|---|---:|---:|
| Neighbor median × inverter multiplier | 2.89% | 3.36% |
| Per-inverter straight line fitted to irradiation | 4.44% | 7.92% |

Both methods had higher median errors on cloudy test days. The energy test assumes the fault boundaries are known. [Estimated versus true energy](figures/energy.png)

On original classified days, the static and neighbor rules flagged 1,591 and 355 events respectively. At Plant 2, inverter WcxssY2VbP4hApt stayed under a confirmed neighbor alarm from 09:30 through the end of the monitoring window on May 22. These are possible faults, not confirmed. [Example beside plant median](figures/possible-fault.png) · [Original alarm intervals](results/original-alarms.csv)

## Limits and next steps

This short record covers two Indian plants, with just four clear test days, all at Plant 1. Weather and plant effects are intertwined. Faults on the same date also share conditions. The simple weather labels describe whole days, and a small moving cloud can affect only part of a plant. The peer median includes the target inverter. A plant-wide shutdown or curtailment can depress the reference itself. The simulation does not introduce those events. Partial days count toward exposure, and gaps can hide faults.

Repeat with independently labeled healthy periods, technician-confirmed faults, multiple seasons and curtailment logs. DOE’s [PVDAQ public datasets](https://data.openei.org/submissions/4568) are a candidate. Check each site's metadata for synchronized individual inverter AC channels and irradiation before comparing detectors.

## Reproduce

Download the four CSV files using the [data guide](data/README.md). In a terminal opened in the project directory, run:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m notebook notebooks/analysis.ipynb
```

Use Python 3.12. In the notebook, choose **Kernel → Restart Kernel and Run All Cells**. The notebook writes the figures and result CSVs and uses a fixed injection seed. The MIT license covers project code. Obtain the original data from its publisher.
