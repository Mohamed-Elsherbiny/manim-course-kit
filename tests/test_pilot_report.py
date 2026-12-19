import runpy
from pathlib import Path
from unittest import TestCase

report = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/pilot_report.py"))["report"]


def trials(task):
    timing = dict(setup_s=600, editing_s=900, render_s=600, other_s=300)
    return [dict(trial=str(i), task=task, assisted="no", completed="yes", **timing) for i in range(1, 6)]


class PilotReport(TestCase):
    def test_independent_tasks(self):
        lessons = trials("lesson")
        rooms = trials("classroom")
        lessons[0]["other_s"] += 1
        rooms[0]["other_s"] += 1
        rooms[1]["assisted"] = "yes"
        rooms[2]["completed"] = "no"
        assert report(lessons + rooms) == {"lesson": (4, 5, "met"), "classroom": (3, 5, "missed")}
        assert report(lessons[1:])["lesson"] == (4, 4, "incomplete")

    def test_invalid_trials(self):
        rows = trials("lesson")
        with self.assertRaises(ValueError):
            report(rows + rows)
        rows[0]["render_s"] = -1
        with self.assertRaises(ValueError):
            report(rows)
