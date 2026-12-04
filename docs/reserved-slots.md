# Protecting severe cases in a weekly review queue

**Decision.** A site operator can inspect five devices each week. Take the first R devices on the severe ranking. Then fill remaining places from the combined severe/persistent ranking, skipping devices already selected. If fewer than R severe devices qualify, the remaining places are available to persistent cases. R ranges from zero to five.

**Experiment.** Reuse the matched peers, 2018 calibration, fixed-seed injections and weekly scoring from the [persistent-loss study](persistent-loss.md). Replay each original and injected California week through all six reservation policies. A new hit requires the target device to enter the weekly list, a combined warning inside the injection interval, and no combined warning in that interval or place on that policy's list for the target on the original data. “Retained hits” counts the exact scenarios also surfaced with zero reservations. A policy may gain a hit under this definition if the target was originally under review for another reason under a different policy. “Severe displaced” counts severe-only top-five device-week entries absent from that policy's original queue. These are operational categories; maintenance records would be needed to determine which entries represent actionable incidents.

**Selection rule.** Using 2022 alone, allow displacement of at most 5% of the original severe device-week entries. Among eligible policies choose the most incremental hits, then fewest displacements, then smallest reservation. The tolerance is an illustrative operator preference. Freeze the choice before running the replay on 2025. The five other 2025 results are sensitivity checks. The 2025 record was previously used in the seven-year project; it is temporally held out for this reservation choice. The week-end ranking is retrospective. Different injections in the same week are paired scenarios, not independent field failures.

**Reproduce.** From the repository root, install the pinned dependencies and download the California electrical CSV and the electrical 2025 increment using the [data guide](../data/README.md). Run:

```bash
python -m src.reserved_slots
```

[Policy summary](../results/reserved-slots/policy-summary.csv) · [Original queues](../results/reserved-slots/weekly-queues.csv) · [Paired injections](../results/reserved-slots/paired-trials.csv)
