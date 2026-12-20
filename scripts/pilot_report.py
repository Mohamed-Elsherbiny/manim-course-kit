"""Summarise five anonymous instructor trials locally. No learner data or network access."""

import csv
import sys
from pathlib import Path

FIELDS = ["trial", "task", "setup_s", "editing_s", "render_s", "other_s", "assisted", "completed"]


def report(rows):
    groups = {"lesson": {}, "classroom": {}}
    for row in rows:
        task, trial = row["task"], row["trial"]
        if task not in groups or trial not in list("12345"):
            raise ValueError("Use lesson or classroom and a trial number from 1 to 5.")
        if trial in groups[task]:
            raise ValueError("Duplicate trial for this task.")
        if any(row[key] not in ("yes", "no") for key in ("assisted", "completed")):
            raise ValueError("Use yes or no for assisted and completed.")
        times = [int(row[k]) for k in FIELDS[2:6]]
        if min(times) < 0:
            raise ValueError("Record nonnegative seconds.")
        elapsed = sum(times[1:])
        if not elapsed and row["completed"] == "yes":
            raise ValueError("A completed trial needs an elapsed time.")
        independent = row["completed"] == "yes" and row["assisted"] == "no"
        groups[task][trial] = independent and (task == "classroom" or elapsed <= 1800)
    result = {}
    for task, trials in groups.items():
        passed = sum(trials.values())
        verdict = "incomplete" if len(trials) < 5 else "met" if passed >= 4 else "missed"
        result[task] = (passed, len(trials), verdict)
    return result


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = csv.DictReader(file)
        if rows.fieldnames != FIELDS:
            raise ValueError("Use the pilot CSV header exactly.")
        return report(rows)


if __name__ == "__main__":
    try:
        results = read(Path(sys.argv[1]))
    except (IndexError, ValueError, OSError, TypeError, csv.Error):
        sys.exit("Check the pilot CSV path, column names, times and unique trial numbers. See docs/pilot.md.")
    for name, (passed, observed, verdict) in results.items():
        print(f"{name}: {passed} independent successes, {observed}/5 recorded, target {verdict}")
