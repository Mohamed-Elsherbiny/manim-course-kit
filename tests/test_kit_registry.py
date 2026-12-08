"""Registry and readable-script checks on the fixture course."""

from __future__ import annotations

import json

import pytest

from course_kit.registry import available_parts, cache_clear, load_course, load_part, project_root
from course_kit.scripts_md import write_scripts


def test_course_and_part_load_with_media_paths(course_root):
    assert load_course().title == "Demo Course"
    assert available_parts() == {"demo": "Demo part"}
    part = load_part("demo")
    assert part.chapter_ids() == ["D01", "D02"] and part.total_target_s == 75
    ch = part.chapter("D02")
    assert ch.part_id == "demo" and ch.completion_key == "demo:D02:complete"
    assert ch.video_path == course_root / "assets" / "video" / "demo" / "D02.mp4"
    assert ch.timing_path == course_root / "assets" / "captions" / "demo" / "D02_timing.json"
    assert ch.audio_path("c02") == course_root / "assets" / "audio" / "demo" / "D02_c02.wav"
    assert ch.word_count == sum(len(c.text.split()) for c in ch.narration)


def test_unknown_part_and_mismatched_narration_are_rejected(course_root):
    with pytest.raises(KeyError):
        load_part("nope")
    path = course_root / "content" / "demo" / "narration" / "D02.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**data, "chapter_id": "D09"}), encoding="utf-8")
    cache_clear()
    with pytest.raises(ValueError, match="declares D09"):
        load_part("demo")


def test_root_is_found_from_a_subdirectory(course_root, monkeypatch):
    monkeypatch.delenv("COURSE_ROOT")
    sub = course_root / "content" / "demo"
    monkeypatch.chdir(sub)
    assert project_root() == course_root.resolve()
    monkeypatch.chdir(course_root.parent)
    with pytest.raises(FileNotFoundError, match="course.json"):
        project_root()


def test_readable_scripts_carry_cues_equations_and_answer(course_root):
    (path,) = [p for p in write_scripts("demo") if p.stem == "D01_script"]
    text = path.read_text(encoding="utf-8")
    assert "**c02 · beat `show_equation`**" in text and "- `y = K u`" in text
    assert "**A. Yes**" in text and "assets/audio/demo/D01_<cue>.wav" in text
