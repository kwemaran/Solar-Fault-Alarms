# Can a disabled persistent-loss alarm be repaired?

The mild alarm fires when the previous eight complete quarter-hour output ratios average below the inverter's calibrated threshold. A threshold of exactly zero makes that comparison impossible for nonnegative power. Six California devices had this issue. An unexplained zero in calibration might represent an outage, a telemetry problem or normal behavior; this experiment cannot distinguish them.

## Protocol

Keep the original 2018 matched peers, operating window, hourly reference multipliers, seed, injections and severe-first five-device queue. Modify only the exactly-zero mild thresholds. For these devices, estimate the fifth percentile using complete rolling windows of eight strictly positive calibration ratios. Require at least 100 eligible windows across 20 days and cap the result at 0.96. These support requirements are design choices. Overlapping windows share measurements. All zeros remain in the subsequent replay; missing intervals break a run. Positive readings still can reflect a partially impaired device.

The control is the published five-reservation replay. Match the candidate to the control on year, week, inverter, start, severity and duration. Count separately new hits gained and lost. Compare membership of the original weekly shortlists as well as total slots. A change in membership can matter even when queue length is unchanged. The severe rule still has first claim on all five slots.

California 2022 and 2025 supply two chronological replay periods; both were examined previously. The comparison evaluates a fixed repair within the existing benchmark. It cannot establish performance at a new operator or confirm faults in the real data.

## Reproduce

From the repository root, use the California downloads listed in the [data guide](../data/README.md), the pinned Python dependencies, and the tracked control tables. Run:

```bash
python -m src.calibration_repair
```

[Device cutoffs and support](../results/calibration-repair/device-calibration.csv) · [Summary](../results/calibration-repair/summary.csv) · [Paired scenarios](../results/calibration-repair/trials.csv) · [Weekly changes](../results/calibration-repair/weeks.csv)
