"""Reject roadmap additions that have no matching issue in the priority queue."""

import re
from pathlib import Path
from unittest import TestCase

ROADMAP = Path(__file__).resolve().parents[1] / "ROADMAP.md"
ISSUE = re.compile(r"\| \[#(\d+)\]\(https://github\.com/Mohamed-Elsherbiny/manim-course-kit/issues/\1\)")
# Existing descriptive checklist entries inherit the following issues.
LEGACY = {
    "Enroll both learners.": {11},
    "Restart the app and confirm": {11},
    "After P0.3c passes,": {17, 18},
    "Before wider rollout,": {10, 17},
    "Use observed instructor difficulties": {18},
    "Import a PDF passage": {30},
    "Download and restore scripts": {30},
    "Export static practice pages": {30},
    "Verify the signed-in path": {11, 12, 13, 15, 18},
}


def gaps(text):
    queue = {}
    issues = set()
    for line in text.splitlines():
        if match := ISSUE.match(line):
            number = int(match[1])
            issues.add(number)
            for key in line.split("|")[3].split():
                queue.setdefault(key, set()).add(number)
    missing = []
    for line in text.splitlines():
        if match := re.match(r"^\s*[-*] \[([ xX])\] (.+)", line):
            task = match[2].replace("**", "")
            key = task.split()[0]
            linked = next((v for prefix, v in LEGACY.items() if task.startswith(prefix)), queue.get(key, set()))
            if not linked.issubset(issues) or not linked or (match[1] == " " and linked == {30}):
                missing.append(task)
    return missing


class RoadmapCoverage(TestCase):
    def test_all_items_have_tickets(self):
        text = ROADMAP.read_text(encoding="utf-8")
        assert "## Ticket queue and evidence" in text
        assert gaps(text) == []
        assert gaps(text + "\n- [ ] NEW.1 Untracked item") == ["NEW.1 Untracked item"]
