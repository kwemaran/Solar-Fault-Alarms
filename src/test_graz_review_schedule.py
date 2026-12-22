"""Independently enumerate dashboard snapshots for the published case times."""
import unittest
from datetime import datetime, timedelta

from src.graz_review_schedule import read, replay, STEP


class ScheduleTest(unittest.TestCase):
    def test_all_schedules_against_snapshot_replay(self):
        cases = [r for r in read("triage-cases.csv") if r["rule"] == "rolling_and_latest"]
        event, = read("physical-intervals.csv")
        end = datetime.fromisoformat(event["end"])
        for cadence, phase, display, seen, timely, _ in replay():
            visible = caught = 0
            for case in cases:
                opened = datetime.fromisoformat(case["opened"])
                last = datetime.fromisoformat(case["last_flag"])
                for slot in range(97):
                    clock = opened + slot * STEP
                    minute = clock.hour * 60 + clock.minute
                    if not 495 <= minute <= 1020 or (minute - 495) % cadence != phase:
                        continue
                    if display == "queued" or clock < last + STEP:
                        visible += 1
                        caught += int(float(case["first_bin_label"]) == 2 and clock < end)
                    break
            self.assertEqual((seen, timely), (visible, caught))
