"""Every coding exercise is sound: its solution passes its tests and its starter fails at least one."""

from __future__ import annotations

import pytest
from course_kit.exercises import check
from course_kit.registry import available_parts, load_part, project_root

CHAPTERS = [ch for part in available_parts() for ch in load_part(part).chapters if ch.exercises]


@pytest.mark.parametrize("chapter", CHAPTERS, ids=lambda c: c.id)
def test_exercises_are_sound(chapter):
    problems = [p for result in check(project_root(), chapter) for p in result.problems()]
    assert not problems, "\n".join(problems)
