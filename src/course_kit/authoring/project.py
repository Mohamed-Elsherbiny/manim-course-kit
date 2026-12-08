"""Project, course and lesson inspection: fresh, read-only, for an explicit course root."""

from __future__ import annotations

import json
import os
import tomllib
from pathlib import Path

import course_kit
from course_kit import content_schema as schema
from course_kit.authoring.model import (
    CourseContentError,
    CourseInfo,
    CueInfo,
    EnvironmentHints,
    LessonInfo,
    LessonPaths,
    LessonSummary,
    NotACourseError,
    PartInfo,
    ProjectInfo,
    SourceInfo,
)
from course_kit.registry import (
    COURSE_FILE,
    STRATEGY_OBJECTS,
    ChapterSpec,
    CourseSpec,
    PartSpec,
    _read_course,
    _read_part,
)

# Chapter fields of the pedagogical strategies, as exposed on LessonInfo.
STRATEGY_FIELDS = (*STRATEGY_OBJECTS, "practice", "exercises")

Root = str | os.PathLike


def course_root(root: Root) -> Path:
    """``root`` resolved to an absolute path; it must contain ``content/course.json``.

    The working folder and ``$COURSE_ROOT`` are never consulted, so a caller can inspect several
    courses in one process (a relative ``root`` is relative to the working folder, like any path).
    """
    if root is None or str(root) == "":
        raise TypeError("an explicit course root is required")
    path = Path(root).resolve()
    if not (path / COURSE_FILE).is_file():
        raise NotACourseError(f"{path} is not a course folder (no {COURSE_FILE.as_posix()})")
    return path


def _read_json(path: Path, rel: str) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CourseContentError(rel, str(exc)) from exc
    if not isinstance(data, dict):
        raise CourseContentError(rel, "must be a JSON object")
    return data


def _defaulted(level: str, data: dict) -> tuple[str, ...]:
    """Fields that may be absent (``content_schema``) and are, so their documented default applies.

    Strategy fields are not listed: the part's strategy decides whether they are needed.
    """
    return tuple(f.name for f in schema.fields(level) if f.required not in ("load", "strategy") and f.name not in data)


def read_course(root: Path) -> CourseSpec:
    try:
        return _read_course(str(root))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise CourseContentError(COURSE_FILE.as_posix(), f"{type(exc).__name__}: {exc}") from exc


def read_part(root: Path, course: CourseSpec, part_id: str) -> PartSpec:
    try:
        return _read_part(part_id, str(root), course)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise CourseContentError(f"content/{part_id}", f"cannot be loaded ({type(exc).__name__}: {exc})") from exc


def read_parts(root: Path) -> tuple[CourseSpec, list[PartSpec]]:
    """The course and every part, freshly read; the first part that cannot load raises."""
    course = read_course(root)
    return course, [read_part(root, course, pid) for pid in course.parts]


# --------------------------------------------------------------------------- project


def _engine_source(root: Path) -> tuple[dict, Path | None]:
    try:
        data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}, None
    sources = data.get("tool", {}).get("uv", {}).get("sources", {})
    source = sources.get("manim-course-kit", sources.get("course-kit", {})) if isinstance(sources, dict) else {}
    if not isinstance(source, dict):
        return {}, None
    path = source.get("path")
    return dict(source), ((root / path).resolve() if isinstance(path, str) else None)


def _git_root(root: Path) -> Path | None:
    for directory in (root, *root.parents):
        if (directory / ".git").exists():
            return directory
    return None


def inspect_project(root: Root) -> ProjectInfo:
    """Identity and surroundings of a course folder. Reads ``course.json`` and ``pyproject.toml`` only."""
    root = course_root(root)
    course = read_course(root)
    source, engine_path = _engine_source(root)
    hints = EnvironmentHints(
        pyproject=(root / "pyproject.toml").is_file(),
        lock=(root / "uv.lock").is_file(),
        venv=(root / ".venv").is_dir(),
        animations=(root / "animations").is_dir(),
        sources=(root / schema.SOURCES_DIR).is_dir(),
        outline=(root / "docs" / "course_outline.json").is_file(),
        engine_source=source,
        engine_path=engine_path,
        engine_path_exists=bool(engine_path and engine_path.exists()),
    )
    return ProjectInfo(
        root=root,
        course_id=course.course_id,
        title=course.title,
        language=course.language,
        schema_version=course.schema_version,
        parts=dict(course.parts),
        git_root=_git_root(root),
        environment=hints,
        engine_version=course_kit.__version__,
    )


# --------------------------------------------------------------------------- course


def _part_info(root: Path, course: CourseSpec, part_id: str) -> PartInfo:
    label = course.parts[part_id]
    try:
        part = read_part(root, course, part_id)
        raw = _read_json(root / "content" / part_id / "lesson.json", f"content/{part_id}/lesson.json")
    except CourseContentError as exc:
        return PartInfo(part_id, label, error=str(exc))
    return PartInfo(
        part_id=part_id,
        label=label,
        title=part.title,
        short_title=part.short_title,
        media_edition=part.media_edition,
        strategy=part.strategy,
        teaching_sequence=part.teaching_sequence,
        learning_outcomes=part.learning_outcomes,
        glossary=part.glossary,
        next_preview=part.next_preview,
        knowledge_check=part.knowledge_check,
        chapter_ids=tuple(part.chapter_ids()),
        activity_ids=tuple(part.activities),
        total_target_s=part.total_target_s,
        defaulted=_defaulted("part", raw),
        driving_problem=part.driving_problem,
        project=part.project,
    )


def inspect_course(root: Root) -> CourseInfo:
    """Course settings and every part. A part that cannot be loaded is listed with its ``error``."""
    root = course_root(root)
    course = read_course(root)
    raw = _read_json(root / COURSE_FILE, COURSE_FILE.as_posix())
    return CourseInfo(
        root=root,
        course_id=course.course_id,
        title=course.title,
        page_title=course.page_title,
        page_icon=course.page_icon,
        language=course.language,
        attribution=course.attribution,
        data_note=course.data_note,
        runtime_modules=course.runtime_modules,
        narration_preview=course.narration_preview,
        schema_version=course.schema_version,
        defaulted=_defaulted("course", raw),
        parts=tuple(_part_info(root, course, pid) for pid in course.parts),
    )


# --------------------------------------------------------------------------- lessons


def _summary_fields(ch: ChapterSpec, position: int, index: int) -> dict:
    return {
        "part_id": ch.part_id,
        "chapter_id": ch.id,
        "title": ch.title,
        "position": position,
        "index_in_part": index,
        "scene_class": ch.scene_class,
        "activity_id": ch.activity_id,
        "target_duration_s": ch.target_duration_s,
        "cues": len(ch.narration),
        "words": ch.word_count,
    }


def _ordered(root: Path) -> list[tuple[int, int, ChapterSpec]]:
    _, parts = read_parts(root)
    found, position = [], 0
    for part in parts:
        for index, ch in enumerate(part.chapters, start=1):
            position += 1
            found.append((position, index, ch))
    return found


def list_lessons(root: Root) -> tuple[LessonSummary, ...]:
    """Every lesson (chapter) in course order: course.json part order, then lesson.json chapter order."""
    return tuple(LessonSummary(**_summary_fields(ch, pos, i)) for pos, i, ch in _ordered(course_root(root)))


def _source_info(root: Path, ref: object) -> SourceInfo:
    try:
        path = schema.resolve_source(root, ref)  # type: ignore[arg-type]
    except ValueError as exc:
        return SourceInfo(str(ref), None, False, str(exc))
    return SourceInfo(ref, path, path.exists())  # type: ignore[arg-type]


def inspect_lesson(root: Root, chapter_id: str) -> LessonInfo:
    """Everything about one lesson (chapter), including the Phase 1 metadata and resolved ``sources``.

    ``sources``, ``prerequisites`` and ``experiments`` are as written; when one is not a list,
    ``sources`` is empty and :func:`validate_project` reports it.
    """
    root = course_root(root)
    found = [item for item in _ordered(root) if item[2].id == chapter_id]
    if not found:
        raise KeyError(f"no chapter {chapter_id!r} in {root}")
    return _lesson_info(root, *found[0])


def _lesson_info(root: Path, pos: int, index: int, ch: ChapterSpec) -> LessonInfo:
    chapter_id = ch.id
    lesson_file = root / "content" / ch.part_id / "lesson.json"
    lesson = _read_json(lesson_file, f"content/{ch.part_id}/lesson.json")
    raw = next(c for c in lesson["chapters"] if isinstance(c, dict) and c.get("id") == chapter_id)
    narration_file = root / "content" / ch.part_id / "narration" / f"{ch.id}.json"
    narr = _read_json(narration_file, f"content/{ch.part_id}/narration/{ch.id}.json")
    sources = ch.sources if isinstance(ch.sources, tuple) else ()
    strategy = lesson.get("strategy", schema.DEFAULT_STRATEGY)
    spec = schema.strategy(strategy)
    steps = tuple(
        s.label for s in spec.steps if not s.optional or all(getattr(ch, f) not in ({}, ()) for f in s.fields)
    )
    return LessonInfo(
        **_summary_fields(ch, pos, index),
        objective=ch.objective,
        prediction=ch.prediction,
        reflection=ch.reflection,
        narration=tuple(CueInfo(c.cue, c.beat, c.text, c.words) for c in ch.narration),
        equations=ch.equations,
        labels=ch.labels,
        sources=tuple(_source_info(root, ref) for ref in sources),
        prerequisites=ch.prerequisites,
        experiments=ch.experiments,
        completion_key=ch.completion_key,
        defaulted=_defaulted("chapter", raw) + _defaulted("narration", narr),
        paths=LessonPaths(
            lesson=lesson_file,
            narration=narration_file,
            script=ch.transcript_path,
            video=ch.video_path,
            captions=ch.caption_path,
            timing=ch.timing_path,
            audio_dir=ch.audio_path("c01").parent,
        ),
        strategy=strategy,
        steps=steps,
        **{name: getattr(ch, name) for name in STRATEGY_FIELDS},
    )
