# Solar Fault Alarms: Telling Inverter Faults from Cloudy Days

**Can neighboring solar inverters distinguish clouds from equipment faults?**

Solar plants raise alarms when an inverter seems to be underperforming. Simple alarms use a fixed power threshold, which can fire constantly on cloudy days. This project tests whether comparing each inverter to its neighbors at the same plant works better. Clouds affect every inverter at once, but a real fault usually affects only one.

I used about a month of public data from two solar plants in India. I injected simulated faults, so I knew exactly where the real problems were, and compared a fixed-threshold alarm with a neighbor-comparison alarm on clear and cloudy days.

## Results

![False alarms by weather and detector](figures/false-alarms.png)

| Alarm | Test weather | Detected / injected | Missed | False events | Inverter-days | False per 100 | Median delay |
|---|---|---:|---:|---:|---:|---:|---:|
| Static | Clear | 22 / 24 | 2 | 18 | 88 | 20.5 | 45 min |
| Neighbor | Clear | 23 / 24 | 1 | 0 | 88 | 0 | 30 min |
| Static | Cloudy | 24 / 24 | 0 | 880 | 660 | 133.3 | 45 min |
| Neighbor | Cloudy | 24 / 24 | 0 | 0 | 660 | 0 | 30 min |

An inverter-day is one device observed on one date. A device can raise multiple alarms in a day. Delay covers detected faults only. [Full event metrics](results/test-results.csv) · [Walk through the notebook](notebooks/analysis.ipynb)

On cloudy test days, the fixed-threshold alarm produced about 133 false alarms per 100 inverter-days, while the neighbor-comparison alarm produced none. Both caught all 24 simulated faults. On the four clear test days, the fixed-threshold alarm produced 18 false alarms and missed 2 of 24 faults, while the neighbor alarm produced none and missed 1. The neighbor alarm also confirmed faults sooner (median 30 vs. 45 minutes), mainly because it needs three low readings instead of four.

The zero needs a caveat. Before injecting faults, I removed readings where an inverter was already far below its neighbors, which is exactly what the neighbor alarm looks for. That made its job easier, so the zero applies to this experiment, not to real plants.

On the original, unfiltered data, the fixed-threshold alarm flagged 1,591 events and the neighbor alarm flagged 355. The neighbor alarm cut the number of alerts an operator would need to review by about 78%, but 355 is still a lot to check by hand.

## How the comparison works

- **Data preparation.** I matched each inverter's AC power readings to its plant's weather sensor by timestamp. Plant 1 records dates day-first, so it needed different parsing. Its DC power is about 10 times its AC power (median ratio 10.22, versus 1.02 at Plant 2), which suggests a units error in the DC column, so I used AC power throughout. When a 15-minute reading is missing, any alarm in progress resets.
- **Clear vs. cloudy days.** Using the early days only, I built a "clear-sky" curve from the highest irradiation seen at each time of day. I then labeled each day by how much sunlight it received compared with that curve and how much the sunlight jumped between readings. After dropping days with too many missing readings, this left 17 clear and 50 cloudy plant-days. ([Weather split](figures/day-classification.png))
- **Clean baseline.** The original data is kept unchanged. For the simulation only, I set aside readings where an inverter was unusually weak compared with others that were producing power. Both alarms run during the same daytime hours, and the neighbor alarm only runs when enough other inverters are reporting.
- **Simulated faults.** I added full outages and partial power drops to stretches of data with no gaps. Because I kept the original readings, I know exactly how much energy each fault removed. ([Answer key](results/fault-answer-key.csv))
- **Tuning.** Using early data only, I measured each inverter's peak output, its usual ratio to its neighbors, and how its power tracks sunlight. I tuned both alarms to catch at least 90% of early faults with the fewest false alarms. The fixed-threshold alarm fires when output stays below half the inverter's peak for four readings (one hour). The neighbor alarm fires when output stays below 70% of what its neighbors predict for three readings (45 minutes).
- **Testing.** I locked those settings and tested on the later days. An alarm counts as catching a fault if the two overlap in time. An alarm starts at the reading that confirms it. If an alarm was already active when a fault began, I counted that as an immediate detection. ([Example fault](figures/example-fault.png))
- **Lost energy.** For each test fault, I estimated lost energy as expected power minus measured power over the fault window. I treated each AC reading as average kW over 15 minutes, so multiplying by 0.25 hours gives kWh.

## Estimating lost energy

| Method for expected power | Median error, clear days | Median error, cloudy days |
|---|---:|---:|
| Neighbor median × inverter's usual ratio | 2.89% | 3.36% |
| Straight-line fit from sunlight, per inverter | 4.44% | 7.92% |

Using neighbors to estimate lost energy was more accurate than using sunlight alone, especially on cloudy days, when the sunlight-based error almost doubled. Both methods were less accurate on cloudy days. This test assumes the exact start and end of each fault are known, which is rarely true in practice. ([Estimated vs. true energy](figures/energy.png))

## Possible real faults in the original data

On the original data, one example stands out. At Plant 2, inverter WcxssY2VbP4hApt triggered a neighbor alarm at 09:30 on May 22 that stayed active for the rest of the day. This and the other flags are possible faults, not confirmed ones, since I don't have maintenance records. ([Example beside plant median](figures/possible-fault.png) · [All original alarm intervals](results/original-alarms.csv))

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

Download the four CSV files using the [data guide](data/README.md). Then, using Python 3.12, open a terminal in the project folder and run:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m notebook notebooks/analysis.ipynb
```

In the notebook, choose **Kernel → Restart Kernel and Run All Cells**. The notebook generates all figures and result files, and it uses a fixed random seed for the simulated faults, so the results are reproducible.

## License

The project code is released under the MIT License. The original data belongs to its publisher; download it from the source linked in the data guide.

## California validation

We froze the alarm settings chosen in India, calibrated equipment references on 2018 data from California's Farm Solar Array, and evaluated 2019. On screened cloudy days the neighbor rule caught 24 of 24 injected faults with zero unmatched alarms. The static rule caught 22 of 24 and raised 114.0 unmatched alarms per 100 inverter-days. Screening removes unusually low peer readings, which favors the neighbor rule.

On original cloudy readings, the neighbor rule raised 16.7 events per 100 inverter-days versus 122.7 for the static rule. These counts measure operator workload. Their causes are unconfirmed. Neighbor-based energy estimates had median absolute errors of 2.07% on clear days and 1.49% on cloudy days. The direction of that weather difference reversed relative to the India experiment.

[California notebook](notebooks/california_validation.ipynb) · [Comparison chart](figures/california-validation.png) · [Result tables](results/california) · [Data and reproduction instructions](data/README.md)

## Can the plant meter explain inverter 19's alerts?

In January 2019 inverter 19 generated 54 confirmed alarm intervals across 31 days. Its peer-estimated shortfall during those windows was 758.2 kWh. We checked each of the 712 quarter hours against the revenue meter, using all 24 inverter readings and a load-dependent reference learned on 2018 measurements. Keeping timestamps aligned gave the smallest median absolute meter-to-inverter difference among tested shifts (12.36 kW).

In 705 quarter hours, ordinary meter disagreement accommodated both a real production shortfall and an inverter reporting error. Two intervals fit only the measured-production explanation, one fit only the reporting-error explanation, and four fit neither. The January data show recurring relative underperformance; the plant meter alone cannot establish its cause or confirm the estimated loss.

Grouping same-inverter alerts on consecutive dates turns 1,487 plant-wide neighbor alerts into 325 candidate cases for 2019. Inverter 19's 304 alerts collapse into one 165-day case. This illustrates the risk of grouping too aggressively. The case list needs operator review and work-order matching before it can measure incidents caught or time saved.

[Executed meter replay](notebooks/meter_replay.ipynb) · [January figure](figures/inverter19-meter.png) · [Candidate cases](results/meter/cases.csv) · [Quarter-hour evidence](results/meter/inverter19-january.csv)

## Seven-year field replay and operator review

We calibrated once in 2018 and applied the same rules to 2019–2025 at California site 2107. On 36,415 cloudy inverter-days the static rule generated 45,601 events and the neighbor rule generated 3,397. The neighbor rule generated fewer events in every test year. An alert count measures the potential review queue; only operator records can establish which alerts deserved action.

![Annual cloudy-day event rates at site 2107](figures/field-years.png)

### Did the injection actually add a warning?

We injected 336 faults across seven years, balanced by fault type and day type in each year. Every injection was replayed on unscreened telemetry with all available peers; we also scored the exact same interval on the original data. The neighbor alarm overlapped 323 injections, and all 323 windows were originally quiet for that rule. The static alarm overlapped 299 injections, but 123 of those windows already contained a static alarm. Only 176 originally quiet windows gained a static warning. Overlap alone would obscure that difference. An existing alarm can still change timing after injection.

Injection sites must have continuous readings passing the original peer-based health screen. That condition favors the neighbor rule and means that even the paired test cannot establish real-world precision or recall. Repeated years cover one plant. Each incomplete inverter-day counts once toward exposure.

### How to run a field review

Start with the [operator review sheet](results/field-years/operator-review.csv). It contains 75 real inverter-days from 2025: 25 with both alarms, 25 with static alerts alone, and 25 with neither. No eligible day had only a neighbor alarm; a day can still have alerts from the two methods at different times. Use the [sampling key](results/field-years/review-sampling-key.csv) only after the reviewer records their assessment. Different groups have different sampling probabilities.

1. Give the reviewer the sampled device and day, original plant telemetry, work orders and curtailment records. Ask them to record the work-order reference and incident onset/restoration when known. Suggested dispositions are confirmed equipment issue, telemetry issue, expected operation, or unknown. Missing service records alone are insufficient to mark a day healthy.
2. Compare the blinded dispositions with each detector. Weight reviewed days by the inverse selection probability for estimates about the monitored 2025 inverter-day population. Report unknowns explicitly. A sampled day can contain multiple incidents.
3. For incident-level recall and delay, separately match the site's complete dated incident register against alarm intervals, including incidents neither detector flagged. Compare operator time and recovery decisions against the site's existing workflow before claiming operational savings.

[Annual results](results/field-years/annual.csv) · [Paired fault outcomes](results/field-years/paired-faults.csv) · [Energy estimates and errors](results/field-years/energy.csv) · [Coverage](results/field-years/coverage.csv) · [Code](src/field_years.py) · [Reproduce](data/README.md)

## How small a physical loss can this alarm detect?

In the California injection replay, the neighbor alarm caught all 168 full outages and 155 of 168 partial faults. All 13 misses were partial faults. This motivated a separate external check using Bradl et al.’s [FHC Twin-Plant dataset](https://doi.org/10.5281/zenodo.18979877) (CC BY 4.0). Researchers in Graz shaded actual modules and changed module tilt while a twin plant provided simultaneous reference measurements. Here the target signal is total DC watts summed across four strings, so this tests transfer across both site and measurement type.

The first seven observed days supplied 175 labeled-normal daytime calibration intervals. One physical intervention remained in the later data: A5 shading on July 15. Across eight complete daytime quarter hours fully inside the intervention, the target plant delivered a median 94.0% of its calibrated expectation. Neither frozen alarm fired during this labeled interval. A persistent but modest loss can stay well above the 70% neighbor cutoff.

Across the full campaign, homogeneous daytime bins labeled A4 shading had a median raw target-to-twin power ratio of 91.7%; for A5 shading it was 94.4%. These descriptive figures include calibration days. The held-out intervention count is too small to estimate field sensitivity. The archive also contains synthetic sensor anomalies, which are excluded from the physical-event labels. The code uses a quarter-hour estimate after at least 27 of 30 samples are present and timestamps confirmation when that interval finishes.

[Held-out physical interval](results/graz/physical-intervals.csv) · [Whole-campaign comparison](results/graz/whole-campaign-physical-bins.csv) · [Reproduce](data/README.md)

## Run a monthly operator audit on a CSV

Export **one site** with columns `timestamp,inverter,ac_kw`. Use interval-start timestamps on the plant's local 15-minute grid and interval-average AC kW. Include a representative preceding month for calibration. Keep private inputs and outputs inside the ignored data directory. Example invocation (replace 110 with your site's actual capacity):

```bash
python -m src.pilot data/site.csv 2020-02-01 2020-03-01 data/audit --site-kw 110
```

The end date is exclusive. Each device needs positive observations on at least seven prior days. Normalize each inverter by its own prior median positive daytime power before taking a fleet median, so changes in the mix of small and large inverters have less influence. Six calibrated reporting devices, including the target, are required. Three consecutive low bins (under 70% of expected) trigger a warning when the third bin finishes. The audit measures shortfall over all three bins and subsequent low bins. This CSV-only variant uses a fixed 08:00–16:00 monitoring window; it does not require weather data. The earlier research thresholds inspired this variant; its field sensitivity still needs separate testing.

Read `coverage.csv` first. Check units, reporting gaps and the suitability of peer groups. Read `cases.csv` for the ranked queue and use `case_id` to inspect supporting quarter hours in `evidence.csv` and alert intervals in `events.csv`. Same-device alerts on consecutive dates share one candidate case. For the leading case, compare the plant meter, maintenance history and curtailment schedule before assigning a cause. A long case can span multiple issues. A known site rating enables a simple scale check: a measured sum exceeding 125% of the rating suppresses absolute energy estimates and switches ranking to affected days. Passing this coarse check does not certify calibration.

| February 2020 public replay | Scored inverter readings | Alerts | Cases | Leading investigation |
|---|---:|---:|---:|---|
| California 2107 | 22,200 | 59 | 15 | Inverter 17, six days, 1,117.8 kWh estimated shortfall |
| Maui Ocean Center 2105 | 4,539 | 20 | 11 | Inverter 06, six alerts across five days; verify units and peer orientation |

Maui adds a roof-mounted site with varied tilt and azimuth. Its eleven inverter files label output in kWh. Treating samples as five-minute interval energy produces a site sum far above the metadata's 110 kW DC rating. Only relative patterns are reportable until the operator confirms channel scaling and aggregation. Ten devices supplied usable February readings. The case counts are review workload; we have no matched work orders for either replay.

[California audit and plot](results/pilot/california) · [Maui audit and plot](results/pilot/maui) · [Download and reproduce](data/README.md)

## Do persistent-loss warnings earn a place in a five-case weekly queue?

We compared severe-only and combined rules with identical matched peers and a five-device weekly budget. A new hit requires a warning during the synthetic loss and a weekly top-five place, with neither an original warning in the window nor an original place for that inverter. The same windows were tested at 5%, 10%, and 15% reductions, lasting two hours, six hours or three monitoring days.

| Test | Paired injection scenarios | New hits, severe only | New hits, combined | Original weekly places filled, severe → combined |
|---|---:|---:|---:|---:|
| California 2022 | 438 | 2 | 59 | 172 → 224 |
| Maui 2021 | 171 | 0 | 3 | 2 → 6 |

Across 51 complete California weeks, the combined rule displaced 19 device-week entries from the original severe-only queues. The implicit cost of stronger sensitivity is important: a five-place cap controls queue length but does not guarantee that valuable cases stay visible. The median first detector warning among incremental hits was two hours at both sites; operators reviewing weekly could see it later.

The lower-tail cutoff was zero for six of 24 calibrated California devices and one of three calibrated Maui devices, making mild-loss warnings impossible for those devices. Historical outages or zero telemetry can contaminate the calibration period. Maui had only one feasible three-day window at the three severities. Treat the rule as experimental. Validate displaced cases against service records before deploying it. A next comparison is to reserve queue places for severe cases and independently screen calibration history for known outages.

[Protocol and definitions](docs/persistent-loss.md) · [Results by severity](results/persistent/summary.csv) · [Paired trial evidence](results/persistent/paired-trials.csv) · [Original weekly queues](results/persistent/original-queues.csv) · [Operator walkthrough draft](docs/operator-walkthrough.md)

## Should severe alerts get first access to the weekly queue?

We tested zero through five protected severe places in a five-device queue. Unused places always return to the combined ranking. In 2022, protecting five was the only policy meeting our illustrative limit of 5% displacement of original severe cases. It restored all 19 displaced severe device-week entries and retained 48 of the 59 incremental injected-loss hits. Protecting two restored only one of the 19.

Frozen before the 2025 policy replay, the five-place rule retained all 97 incremental hits in 459 synthetic scenarios and all 89 original severe entries. The unrestricted queue would have displaced one severe entry that year. Both policies filled 224 places across the test weeks. The cost of severe-first prioritization differed by year, and the severity labels still need operator adjudication.

[Experiment and reproduction](docs/reserved-slots.md) · [All six policies](results/reserved-slots/policy-summary.csv)

## Can calibration recover disabled mild-loss warnings?

Six of 24 California mild-loss cutoffs were exactly zero. Each device had enough uninterrupted positive calibration data to estimate a replacement. We replayed the severe-first weekly queue with only these six cutoffs changed; reported zeros remained eligible during evaluation.

| Replay | Injection scenarios | Original → repaired incremental hits | Gains / losses on paired scenarios | Original → repaired weekly places filled across the year |
|---|---:|---:|---:|---:|
| 2022 | 438 | 48 → 44 | 5 / 9 | 224 → 240 |
| 2025 | 459 | 97 → 123 | 34 / 8 | 224 → 243 |

The repaired devices accounted for 25 incremental hits in 2025, up from zero on those devices. In 2022 they gained one net hit, while the other devices lost five net hits under the shared review budget. Repairing a disabled threshold can change which devices receive attention. The device diagnostic is useful now; the repair remains experimental pending independent calibration labels and operator review.

[Protocol](docs/calibration-repair.md) · [Device diagnostics](results/calibration-repair/device-calibration.csv) · [Paired results](results/calibration-repair/summary.csv)

## Operator review of the calibration change

The original and repaired severe-first queues selected 528 distinct California inverter-weeks across the two replay years. They agreed on 403 entries. Only the **125 entries selected by exactly one policy** affect the change in actionable cases delivered. Inverter 23 alone accounted for 33 of the 80 additions. Repeated selections can represent the same underlying issue, so the unit here is a device-week.

[Changed-only review sheet (125 rows)](results/queue-review/changed-only.csv) · [Full blinded sheet (528 rows)](results/queue-review/operator-sheet.csv) · [Policy key for the analyst](results/queue-review/key.csv)

Give the reviewer a private copy of either sheet, without the key. For each row, review the Monday–Sunday week ending on the supplied date, using California site 2107 records. Mark **actionable** if the evidence justified an investigation or corrective action that week, **no_action** if the evidence supports closing it, or **unknown** when records are insufficient. Record the supporting work order or evidence privately. Keep repeated weeks linked to the same ticket where applicable. The compact sheet omits shared entries, including rank changes; use the full sheet to investigate overall queue quality.

Regenerate with `python -m src.queue_review`. Score a completed private copy with `python -m src.queue_review --score data/private-review.csv`. The scorer prints bounds on the change in actionable entries: confirmed actionable additions minus confirmed actionable removals, allowing unresolved additions or removals to go either way. Shared selections cancel. With no operator labels, the possible net change ranges from −16 to +32 in 2022 and −29 to +48 in 2025. These are logical bounds, not confidence intervals or estimates of repair savings. Incidents missed by both policies require a separate complete incident register.

## Could a two-hour warning catch the physical shading that the severe alarm missed?

Yes, in one independently labeled Graz experiment. During the July 15, 2025 A5 shading intervention, the target produced about 94% of its expected power. We transferred the existing persistent-loss rule to the simultaneous twin-plant reference. The cutoff was 96% of expected output, calibrated from 121 overlapping normal two-hour windows in the first seven observed days. We kept the quarter-hour coverage and daytime filters from the earlier Graz replay.

The persistent rule flagged the only complete two-hour window wholly inside the shading interval. That window closed at 16:00, **131.5 minutes after shading began**. The severe rule flagged none of its six complete windows inside the intervention. The persistent rule flagged none of 354 fully normal two-hour windows. These windows overlap and represent observations of one target.

**Review burden:** across all eligible held-out data, the persistent rule flagged 39 window endings, grouped into six uninterrupted warning runs. Of those endings, 38 had mixed or incomplete label histories. They cannot all be credited as shading detections or counted as false alarms. Only one window contained shading throughout. The result supports checking a persistent warning against the underlying telemetry before dispatch. The intervention was already known from the earlier analysis; this is a retrospective transfer test with independent labels. It supplies no estimate of field recall, maintenance savings or preventable energy loss.

[Counts and first confirmation times](results/graz/persistence.csv) · [Experiment code](src/graz_persistence.py) · [Dataset citation and download](data/README.md). After downloading the two pinned Graz files, run `python -m src.graz_persistence` from the repository root. Confirmation times use the source clock and mark the end of a complete window.

## Does checking the latest reading reduce the operator's review workload?

On the Graz holdout, adding one condition cut flagged quarter-hours from **39 to 17**, but distinct reviews fell only from **six to five**. We compared the existing two-hour rule with the same rule requiring the latest complete quarter-hour also to fall below the calibrated 96% threshold. A review opens on the first flag and stays open through consecutive flags. This is a retrospective replay of a proposed workflow.

Both rules first opened the July 15 shading case at **15:15**, 86.5 minutes after the independently recorded start. At opening, the latest quarter-hour was wholly labeled A5 shading and delivered 93.95% of expected DC power. The two-hour history still included pre-intervention time. The earlier study's **16:00** result answers a stricter question: when was the entire two-hour history inside the intervention?

The latest-reading check removed the July 11 opening, when the target was already at 100.77% of expected power and the latest bin was labeled normal. Both rules still opened four cases during other anomaly labels (6 or 7). Requiring current evidence mostly shortened open warnings. The financial value of those shorter warnings depends on whether the operator reviews each new case or receives repeated notifications. A normal label at opening cannot establish that earlier evidence lacked value. Only one held-out physical intervention was available and there are no dispatch or work-order outcomes.

[Case-by-case results](results/graz/triage-cases.csv) · [Summary](results/graz/triage-summary.csv). Use the [pinned Graz files](data/README.md), then run `python -m src.graz_triage` and `python -m unittest src.test_graz_triage`. The comparison reuses the earlier split, coverage filters and normal calibration bins. Holdout labels are used only for scoring. A bin label describes the observed samples, and mixed or unknown labels are retained. Run-ending timestamps denote the last positive confirmation, not the time a technician closed a ticket.

## Would a dashboard check catch the shading while it was still happening?

The Graz warning opened at 15:15 on July 15, 2025. Its last positive confirmation was at 16:00. Researchers recorded shading through 20:35. We replayed the five previously published latest-reading cases under two display policies: a live flag that expires at the next unflagged quarter-hour, and a queue that retains each case until the first check.

| Time between checks | Daily schedules tried | Live display saw shading before it ended | Queue saw shading before it ended |
|---|---:|---:|---:|
| 15 minutes | 1 | 1 | 1 |
| 1 hour | 4 | 4 | 4 |
| 2 hours | 8 | 4 | 8 |
| 4 hours | 16 | 4 | 8 |

Each schedule starts at a different quarter-hour offset and repeats daily inside an assumed 08:15–17:00 shift, including weekends. We count a check exactly at confirmation as visible. Queued cases can carry over to the next day. Across four-hour schedules all five cases eventually reached the queue reviewer, but half the schedules first showed the shading the following day. Keeping a case available solves the disappearance problem. It can still reach an operator too late to observe the condition.

The rows reuse one independently labeled physical intervention and the frozen Graz detector. Counts describe alternative clock schedules, not independent faults or estimated probabilities. Other queued cases contribute to review volume and have no verified maintenance outcome. The simulation assumes immediate review at each check and provides no measurement of technician availability, actual dispatch or recovered energy.

Run `python -m src.graz_review_schedule` and `python -m unittest src.test_graz_review_schedule` from the repository root. The experiment reads only the tracked episode summaries. [All schedules and delays](results/graz/review-schedules.csv) · [Input cases](results/graz/triage-cases.csv) · [Physical intervention record](results/graz/physical-intervals.csv)

## Would string measurements have caught the Graz shading sooner?

On July 15, a review of string S4 would have opened at **14:30**, 41.5 minutes after the recorded shading began and 45 minutes before the earlier whole-plant persistent warning. The first 45-minute window wholly inside the intervention ended at **14:45**. S4 was the only string flagged in all six complete shading windows. Its latest output in those windows was 78–80% of its peer-based expectation, while the whole plant delivered 94% of its twin-based expectation (rounded). The intervention label establishes when shading occurred. We have no independent string-level adjudication in this analysis.

Both arms used the same fixed rule: three successive quarter-hours below 90% of normal, on the same eligible timestamps. One arm compared each string against its three neighbors, then opened a single plant case when any string qualified. The control compared total DC output against the simultaneous twin plant. On the holdout the string rule opened **four** cases and the control opened **two**. Neither flagged any of 472 windows with normal labels throughout. Two openings were shared. The string rule added the shading case and a case that opened under anomaly label 7. These are reviews a person would receive; their maintenance value is unknown.

We computed string power from simultaneous voltage and current, requiring 27 of 30 paired samples per quarter-hour, the earlier daytime and irradiance filters, and positive peer references. Each channel's normal multiplier was its median ratio over 175 labeled-normal calibration bins in the first seven observed days. The twin is needed here for matched coverage and the control. The string prediction itself uses only the target plant. Missing bins break streaks. Consecutive flags form one case even if the flagged channel changes. Times are window ends on the source clock. The 14:30 window included pre-intervention readings.

This retrospective test reuses a known intervention on one four-string plant. The rule was fixed before calculating these results. Overlapping windows measure sustained evidence from one event. A loss shared across all strings can disappear from a within-plant comparison. Independent string-specific fault records at a second site would test whether the suggested inspection target is actually correct.

[Matched results](results/graz/string-peer-summary.csv) · [Review openings](results/graz/string-peer-cases.csv) · [Shading-window comparisons](results/graz/string-peer-event.csv). With the two [hash-checked Graz files](data/README.md) in place, run `python -m src.graz` to generate the intervention record, then `python -m src.graz_string_peers` and `python -m unittest src.test_graz_string_peers`.
