"""Replay staffed dashboard checks against published Graz warning runs."""
import csv
from datetime import datetime, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "results/graz"
STEP = timedelta(minutes=15)


def read(name):
    with (OUT / name).open() as file:
        return list(csv.DictReader(file))


def next_check(opened, cadence, phase):
    """Check every cadence minutes from 08:15 + phase through 17:00, daily."""
    day = opened.replace(hour=8, minute=15, second=0, microsecond=0)
    for offset in (0, 1):
        start = day + timedelta(days=offset)
        for minutes in range(phase, 526, cadence):
            check = start + timedelta(minutes=minutes)
            if check >= opened:
                return check
    raise ValueError("Schedule must contain at least one daily check")


def replay():
    cases = [r for r in read("triage-cases.csv") if r["rule"] == "rolling_and_latest"]
    event, = read("physical-intervals.csv")
    start, end = [datetime.fromisoformat(event[k]) for k in ("start", "end")]
    for cadence in (15, 60, 120, 240):
        for phase in range(0, cadence, 15):
            for display in ("live", "queued"):
                seen = timely = 0
                lag = ""
                for case in cases:
                    opening = datetime.fromisoformat(case["opened"])
                    last = datetime.fromisoformat(case["last_flag"])
                    check = next_check(opening, cadence, phase)
                    if display == "live" and check >= last + STEP:
                        continue
                    seen += 1
                    if start <= opening < end and check < end:
                        timely += 1
                        lag = (check - opening).total_seconds() / 60
                yield (cadence, phase, display, seen, timely, lag)


if __name__ == "__main__":
    with (OUT / "review-schedules.csv").open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["cadence_min", "offset_from_0815_min", "display", "cases_seen",
                         "shading_cases_seen_before_end", "minutes_from_alert_to_timely_review"])
        writer.writerows(replay())
