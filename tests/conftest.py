from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from course_kit.registry import cache_clear

FIXTURE = Path(__file__).resolve().parent / "fixture_course"


@pytest.fixture
def course_root(tmp_path, monkeypatch) -> Path:
    """A writable copy of the fixture course, selected through ``COURSE_ROOT``."""
    root = tmp_path / "course"
    shutil.copytree(FIXTURE, root)
    monkeypatch.setenv("COURSE_ROOT", str(root))
    cache_clear()
    yield root
    cache_clear()
