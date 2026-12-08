"""Phase 1 content contract: optional metadata, schema versions, strategy and source paths (fixture course)."""

from __future__ import annotations

import dataclasses
import json
import os
from pathlib import Path

import pytest
from strategy_examples import use_strategy

from course_kit import content_schema as schema
from course_kit.narration import tts
from course_kit.registry import ChapterSpec, CourseSpec, PartSpec, cache_clear, load_course, load_part
from course_kit.scripts_md import chapter_script
from course_kit.validate import validate_course

DOCS = Path(__file__).resolve().parents[1] / "docs" / "COMPATIBILITY_CONTRACT.md"


@pytest.fixture
def course(course_root) -> Path:
    """The fixture course with scene classes, so that it validates cleanly before each edit."""
    (course_root / "animations").mkdir()
    (course_root / "animations" / "demo.py").write_text(
        "class FirstChapter(NarratedScene):\n    pass\n\n\nclass SecondChapter(NarratedScene):\n    pass\n",
        encoding="utf-8",
    )
    assert validate_course(course_root) == []
    return course_root


def _edit(path: Path, change) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data), encoding="utf-8")
    cache_clear()


def _course_json(root: Path, **values) -> None:
    _edit(root / "content" / "course.json", lambda d: d.update(values))


def _part(root: Path, **values) -> None:
    _edit(root / "content" / "demo" / "lesson.json", lambda d: d.update(values))


def _chapter(root: Path, index: int, **values) -> None:
    _edit(root / "content" / "demo" / "lesson.json", lambda d: d["chapters"][index].update(values))


# --------------------------------------------------------------------------- schema version and strategy


def test_schema_version_is_optional_and_checked_when_present(course):
    assert load_course().schema_version == schema.SCHEMA_VERSION == 1
    _course_json(course, schema_version=1)
    assert validate_course(course) == [] and load_course().schema_version == 1
    for bad in ("1", True, 1.0):
        _course_json(course, schema_version=bad)
        assert [p for p in validate_course(course) if "must be an integer" in p], bad
    _course_json(course, schema_version=2)
    assert validate_course(course) == [
        "content/course.json: schema_version 2 is newer than this course-kit supports (1); upgrade course-kit"
    ]
    _course_json(course, schema_version=0)
    assert any("schema_version 0 is not supported" in p for p in validate_course(course))


def test_explicit_pwer_strategy_equals_the_default_and_others_are_reported(course):
    default = load_part("demo")
    assert default.strategy == "pwer"
    _part(course, strategy="pwer")
    assert load_part("demo") == default and validate_course(course) == []  # the app sees the same part
    _part(course, strategy="flipped")
    (problem,) = validate_course(course)
    assert f"strategy 'flipped' is not supported (supported: {', '.join(schema.STRATEGIES)})" in problem
    assert load_part("demo").teaching_sequence == default.teaching_sequence


# --------------------------------------------------------------------------- pedagogical strategies


@pytest.mark.parametrize("strategy", schema.STRATEGIES)
def test_every_strategy_validates_with_its_fields_and_keeps_pwer_scripts(course, strategy):
    before = [chapter_script(ch) for ch in load_part("demo").chapters]
    use_strategy(course, strategy)
    assert validate_course(course) == []
    part = load_part("demo")
    spec = schema.STRATEGY_SPECS[strategy]
    for name in spec.chapter_fields:
        assert all(getattr(ch, name) for ch in part.chapters), name
    for name in spec.part_fields:
        assert getattr(part, name)
    scripts = [chapter_script(ch) for ch in part.chapters]
    assert (scripts == before) == (strategy == "pwer")


def test_strategies_report_missing_and_malformed_fields(course):
    use_strategy(course, "worked_examples")
    lesson = course / "content" / "demo" / "lesson.json"
    _edit(lesson, lambda d: d["chapters"][0].pop("practice"))
    _edit(lesson, lambda d: d["chapters"][1]["worked_example"].update(steps=[{"work": "only one"}]))
    problems = validate_course(course)
    assert "content/demo/lesson.json: chapter D01 needs 'practice' for strategy worked_examples" in problems[0]
    assert "D02 worked_example: 'steps' must list at least two steps" in problems[1]
    assert len(problems) == 2
    use_strategy(course, "mastery")
    _edit(lesson, lambda d: d["chapters"][0]["mastery"].update(threshold=1.5))
    _edit(lesson, lambda d: d.pop("project", None))
    assert validate_course(course) == [
        "content/demo/lesson.json: D01 mastery: 'threshold' must be a number with 0 < threshold <= 1 (found 1.5)"
    ]
    use_strategy(course, "project_based")
    _edit(lesson, lambda d: d.pop("project"))
    assert validate_course(course) == [
        "content/demo/lesson.json: needs 'project' for strategy project_based (" + schema.SHAPES["project"] + ")"
    ]


def test_only_the_default_strategy_needs_both_questions_to_load(course):
    lesson = course / "content" / "demo" / "lesson.json"
    _edit(lesson, lambda d: d["chapters"][0].pop("prediction"))
    with pytest.raises(KeyError):
        load_part("demo")
    _part(course, strategy="poe")  # loads; validate names the missing fields
    assert load_part("demo").chapters[0].prediction == {}
    problems = validate_course(course)
    assert "chapter D01 needs 'prediction' for strategy poe" in problems[0]
    assert all("needs 'explanation'" in p for p in problems[1:]) and len(problems) == 3


def test_strategy_fields_are_checked_even_when_the_strategy_does_not_use_them(course):
    _chapter(course, 0, explanation={"prompt": "Why?"})
    assert validate_course(course) == ["content/demo/lesson.json: D01 explanation: needs a non-empty 'model_answer'"]


# --------------------------------------------------------------------------- chapter sources


def test_chapter_sources_resolve_inside_the_sources_folder(course):
    notes = course / "sources" / "md" / "notes.md.md"
    notes.parent.mkdir(parents=True)
    notes.write_text("# Notes", encoding="utf-8")
    _chapter(course, 0, sources=["sources/md/notes.md.md", "sources\\md"])
    assert load_part("demo").chapter("D01").sources == ("sources/md/notes.md.md", "sources\\md")
    assert validate_course(course) == []
    assert schema.resolve_source(course, "sources\\md\\notes.md.md") == notes.resolve()

    _chapter(course, 0, sources=["sources/md/missing.md"])
    (problem,) = validate_course(course)
    assert "chapter D01: source 'sources/md/missing.md' does not exist" in problem
    _chapter(course, 0, sources="sources/md/notes.md.md")
    assert "'sources' must be a list of non-empty strings" in validate_course(course)[0]


UNSAFE = [
    "C:\\Windows\\win.ini",
    "C:sources\\a.md",
    "\\\\server\\share\\sources\\a.md",
    "/etc/passwd",
    "\\sources\\a.md",
    "sources/../pyproject.toml",
    "sources\\md\\..\\..\\content\\course.json",
    "docs/notes.md",
    "sources",
    "sources/md/a.md:secret",
    " ",
]


@pytest.mark.parametrize("ref", UNSAFE)
def test_unsafe_source_references_are_rejected(course, ref):
    with pytest.raises(ValueError):
        schema.resolve_source(course, ref)
    _chapter(course, 1, sources=[ref])
    assert any(f"chapter D02: source {ref!r}" in p or "non-empty strings" in p for p in validate_course(course))


def test_sources_cannot_escape_through_a_link(course, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.md").write_text("x", encoding="utf-8")
    link = course / "sources" / "linked"
    link.parent.mkdir()
    if os.name == "nt":
        import _winapi

        _winapi.CreateJunction(str(outside), str(link))
    else:
        link.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="link or junction"):
        schema.resolve_source(course, "sources/linked/secret.md")


# --------------------------------------------------------------------------- prerequisites and experiments


def test_prerequisites_reference_earlier_chapters(course):
    _chapter(course, 1, prerequisites=["D01"])
    assert validate_course(course) == [] and load_part("demo").chapter("D02").prerequisites == ("D01",)
    cases = {
        "lists itself as a prerequisite": (1, ["D02"]),
        "prerequisite X09 is not a chapter of this course": (1, ["X09"]),
        "lists D01 more than once": (1, ["D01", "D01"]),
        "'prerequisites' must be a list of non-empty strings": (1, "D01"),
        "prerequisite D02 comes later in the course": (0, ["D02"]),  # D01 <-> D02 would be a cycle
    }
    for message, (index, value) in cases.items():
        _chapter(course, 1, prerequisites=["D01"])
        _chapter(course, 0, prerequisites=[])
        _chapter(course, index, prerequisites=value)
        assert any(message in p for p in validate_course(course)), message


def test_experiments_are_opaque_course_keys(course):
    _chapter(course, 0, experiments=["P1-FO-TRAIN|train", "anything the course records"])
    assert validate_course(course) == []
    assert load_part("demo").chapter("D01").experiments == ("P1-FO-TRAIN|train", "anything the course records")
    for bad in ([""], [1], ["a", "a"], {"a": 1}):
        _chapter(course, 0, experiments=bad)
        assert any("'experiments'" in p for p in validate_course(course)), bad


# --------------------------------------------------------------------------- compatibility


def test_metadata_does_not_change_scripts_or_narration_keys(course):
    settings, lexicon = tts.TTSSettings.load(course), tts.Lexicon.load(course)
    before = load_part("demo").chapter("D02")
    keys = [s.key for s in tts.chapter_segments(before, settings, lexicon)]
    _chapter(course, 1, prerequisites=["D01"], experiments=["E|train"], sources=[])
    after = load_part("demo").chapter("D02")
    assert chapter_script(after) == chapter_script(before)
    assert [s.key for s in tts.chapter_segments(after, settings, lexicon)] == keys


def test_narration_segments_still_reject_unknown_keys(course):
    path = course / "content" / "demo" / "narration" / "D01.json"
    _edit(path, lambda d: d["segments"][0].update(speaker="narrator"))
    with pytest.raises(TypeError):
        load_part("demo")
    assert any("content/demo: cannot be loaded (TypeError" in p for p in validate_course(course))


def test_specs_keep_positional_construction_and_equality(tmp_path):
    course = CourseSpec("c", "T", "T", ":x:", {"p": "P"}, tmp_path, "", "", (), {}, "en")
    assert course.schema_version == 1 and course == CourseSpec("c", "T", "T", ":x:", {"p": "P"}, tmp_path)
    ch = ChapterSpec(*["x"] * 6, 30.0, *[tmp_path] * 4, (), (), (), {}, {}, "p:x:complete")
    assert (ch.sources, ch.prerequisites, ch.experiments) == ((), (), ())
    assert dataclasses.replace(ch, sources=("sources/a.md",)) != ch
    part = PartSpec("p", "T", "S", "", (), (ch,), {}, {}, (), {}, "")
    assert part.strategy == "pwer" and part == PartSpec("p", "T", "S", "", (), (ch,), {})


def test_contract_document_contains_the_schema_tables():
    text = DOCS.read_text(encoding="utf-8")
    assert schema.strategy_table() in text, "regenerate the strategy table (content_schema.strategy_table)"
    readme = (DOCS.parents[1] / "README.md").read_text(encoding="utf-8")
    assert schema.strategy_table() in readme, "regenerate the README strategy table (content_schema.strategy_table)"
    for level in schema.LEVELS:
        assert schema.markdown_table(level) in text, f"regenerate the {level} table (content_schema.markdown_table)"
