"""Read access for Course Studio: the authoring services, cached per course fingerprint.

The services read fresh on every call; the cache only avoids recomputing them on every Streamlit
rerun. Its key includes a cheap fingerprint (paths, sizes and modification times of the course's
content, scenes and packaged media), so an edit made anywhere is seen on the next rerun.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import streamlit as st

from course_kit.authoring import artifacts as artifact_checks
from course_kit.authoring.model import ChapterArtifacts, CourseContentError

WATCHED = ("content", "animations", "assets", "src", "data", "sources/md", "docs")
SKIP = {"__pycache__", ".pytest_cache", ".ruff_cache"}


def fingerprint(root: Path) -> str:
    h = hashlib.sha256()
    for name in WATCHED:
        top = root / name
        if not top.is_dir():
            continue
        for directory, dirs, files in os.walk(top):
            dirs[:] = sorted(d for d in dirs if d not in SKIP)
            for f in sorted(files):
                try:
                    st_ = os.stat(os.path.join(directory, f))
                except OSError:
                    continue
                h.update(f"{directory}/{f}:{st_.st_size}:{st_.st_mtime_ns}\n".encode())
    return h.hexdigest()


def refresh() -> None:
    st.cache_data.clear()


@st.cache_data(show_spinner=False, max_entries=32)
def project(root: str, fp: str):
    from course_kit.authoring import inspect_project

    return inspect_project(root)


@st.cache_data(show_spinner=False, max_entries=32)
def course(root: str, fp: str):
    from course_kit.authoring import inspect_course

    return inspect_course(root)


@st.cache_data(show_spinner=False, max_entries=32)
def lessons(root: str, fp: str) -> tuple:
    """Lessons of every loadable part, in course order (a part that cannot load is left out)."""
    from course_kit.authoring.model import LessonSummary
    from course_kit.authoring.project import _summary_fields

    return tuple(LessonSummary(**_summary_fields(ch, pos, index)) for pos, index, ch in _loadable(root))


def _loadable(root: str) -> list:
    """``(position, index in part, ChapterSpec)`` of every chapter of the parts that can be loaded."""
    from course_kit.authoring.project import read_course, read_part

    root_path = Path(root)
    course_spec, found, position = read_course(root_path), [], 0
    for part_id in course_spec.parts:
        try:
            part = read_part(root_path, course_spec, part_id)
        except CourseContentError:
            continue
        for index, ch in enumerate(part.chapters, start=1):
            position += 1
            found.append((position, index, ch))
    return found


@st.cache_data(show_spinner=False, max_entries=64)
def lesson(root: str, fp: str, chapter_id: str):
    """The lesson; when another part cannot be loaded, positions count only the loadable parts."""
    from course_kit.authoring import inspect_lesson
    from course_kit.authoring.project import _lesson_info

    try:
        return inspect_lesson(root, chapter_id)
    except CourseContentError:
        item = next((i for i in _loadable(root) if i[2].id == chapter_id), None)
        if item is None:
            raise
        return _lesson_info(Path(root).resolve(), *item)


@st.cache_data(show_spinner=False, max_entries=32)
def validation(root: str, fp: str):
    from course_kit.authoring import validate_project

    return validate_project(root)


@st.cache_data(show_spinner=False, max_entries=32)
def chapter_artifacts(root: str, fp: str) -> dict[str, ChapterArtifacts]:
    """Artifact status per chapter id, for every part that can be loaded."""
    from course_kit.authoring.project import read_course, read_part

    root_path = Path(root)
    course_spec = read_course(root_path)
    settings, lexicon, problem = artifact_checks.narration_inputs(root_path)
    found = {}
    for part_id in course_spec.parts:
        try:
            part = read_part(root_path, course_spec, part_id)
        except CourseContentError:
            continue
        for ch in part.chapters:
            found[ch.id] = artifact_checks.chapter_artifacts(ch, settings, lexicon, problem)
    return found


@st.cache_data(show_spinner=False, max_entries=32)
def build_plan(root: str, fp: str, parts: tuple, chapters: tuple, quality: str | None, include_unverified: bool):
    from course_kit.authoring import plan_build

    return plan_build(
        root,
        parts=list(parts) or None,
        chapters=list(chapters) or None,
        quality=quality,
        include_unverified=include_unverified,
    )


def chapter_spec(root: str, part_id: str, chapter_id: str):
    """The registry's ChapterSpec (fresh read, explicit root) for media paths and the slide player."""
    from course_kit.registry import _read_course, _read_part

    return _read_part(part_id, root, _read_course(root)).chapter(chapter_id)


def lesson_json(root: str, part_id: str) -> dict:
    try:
        return json.loads((Path(root) / "content" / part_id / "lesson.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def read_text(path: Path, limit: int = 200_000) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")[:limit]
    except OSError:
        return ""


def scene_source(root: str, part_id: str, scene_class: str) -> str:
    """The source of one scene class, extracted with ``ast`` (the module is never imported)."""
    import ast

    path = Path(root) / "animations" / f"{part_id}.py"
    text = read_text(path)
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        return f"# {path.name} cannot be parsed: {exc}"
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == scene_class:
            return ast.get_source_segment(text, node) or ""
    return f"# class {scene_class} not found in animations/{part_id}.py"


def timing(path: Path) -> dict | None:
    try:
        return artifact_checks.read_timing(path)
    except (OSError, ValueError):
        return None
