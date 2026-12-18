"""Course registry: course settings, part metadata and narration loaded from ``content/``.

A course root contains ``content/course.json`` (title, parts and app texts) and, per part,
``content/<part>/lesson.json`` plus ``content/<part>/narration/<chapter>.json``. App-facing media
lives under ``assets/{video,captions,audio}/<part>/``.

The root is ``$COURSE_ROOT`` when set, otherwise the nearest directory at or above the working
directory that contains ``content/course.json``.
"""

from __future__ import annotations

import json
import os
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from course_kit.content_schema import DEFAULT_PYODIDE_URL, DEFAULT_STRATEGY, SCHEMA_VERSION
from course_kit.content_schema import strategy as schema_strategy

ROOT_ENV = "COURSE_ROOT"
COURSE_FILE = Path("content") / "course.json"
# Chapter strategy fields that are JSON objects (``practice`` is a list).
STRATEGY_OBJECTS = (
    "explanation",
    "inquiry",
    "conclusion",
    "worked_example",
    "problem",
    "solution",
    "milestone",
    "mastery",
)
# Reading-time estimate for cues without audio (silent edition) and the pause added after each cue.
WORDS_PER_SECOND = 2.15
CUE_PAD = 0.6


_active_root = ContextVar[Path | None]("course_root", default=None)


@contextmanager
def course_context(root: str | Path):
    """Select a course for this render without changing other sessions or the environment."""
    token = _active_root.set(Path(root).resolve())
    try:
        yield load_course()
    finally:
        _active_root.reset(token)


def project_root() -> Path:
    active = _active_root.get()
    if active is not None:
        return active
    env = os.environ.get(ROOT_ENV)
    if env:
        return Path(env).resolve()
    here = Path.cwd().resolve()
    for directory in (here, *here.parents):
        if (directory / COURSE_FILE).is_file():
            return directory
    raise FileNotFoundError(
        f"no {COURSE_FILE.as_posix()} at or above {here}; run from the course root or set {ROOT_ENV}"
    )


@dataclass(frozen=True)
class CourseSpec:
    """Course-wide settings from ``content/course.json``."""

    course_id: str
    title: str
    page_title: str
    page_icon: str
    parts: dict[str, str]
    root: Path
    attribution: str = ""
    data_note: str = ""
    runtime_modules: tuple[str, ...] = ()
    narration_preview: dict = field(default_factory=dict)
    language: str = "en"
    schema_version: int = SCHEMA_VERSION
    pyodide_url: str = DEFAULT_PYODIDE_URL


def _optional_list(value):
    """JSON lists become tuples; any other value is kept as is so ``validate`` can report its type."""
    return tuple(value) if isinstance(value, list) else value


@lru_cache(maxsize=8)
def _load_course(root: str) -> CourseSpec:
    return _read_course(root)


def _read_course(root: str, text: str | None = None) -> CourseSpec:
    """Read ``content/course.json`` without the cache (the authoring services read fresh).

    ``text`` is used instead of the file's content (change proposals validate edits in memory).
    """
    raw = (Path(root) / COURSE_FILE).read_text(encoding="utf-8") if text is None else text
    data = json.loads(raw)
    if not data.get("parts"):
        raise ValueError(f"{COURSE_FILE.as_posix()} lists no parts")
    return CourseSpec(
        course_id=data["course_id"],
        title=data["title"],
        page_title=data.get("page_title", data["title"]),
        page_icon=data.get("page_icon", ":material/school:"),
        parts=dict(data["parts"]),
        root=Path(root),
        attribution=data.get("attribution", ""),
        data_note=data.get("data_note", ""),
        runtime_modules=tuple(data.get("runtime_modules", ())),
        narration_preview=data.get("narration_preview", {}),
        language=data.get("language", "en"),
        schema_version=data.get("schema_version", SCHEMA_VERSION),
        pyodide_url=data.get("pyodide_url", DEFAULT_PYODIDE_URL),
    )


def load_course(root: str | Path | None = None) -> CourseSpec:
    return _load_course(str(Path(root) if root else project_root()))


def available_parts(root: str | Path | None = None) -> dict[str, str]:
    """Part id -> sidebar label, in course order."""
    return dict(load_course(root).parts)


def parts_if_in_course() -> list[str]:
    """Part ids of the current course, or an empty list outside a course (for CLI choices)."""
    try:
        return list(available_parts())
    except (FileNotFoundError, ValueError, KeyError):
        return []


@dataclass(frozen=True)
class NarrationCue:
    cue: str
    beat: str
    text: str

    @property
    def words(self) -> int:
        return len(self.text.split())


@dataclass(frozen=True)
class ChapterSpec:
    id: str
    part_id: str
    title: str
    scene_class: str
    objective: str
    activity_id: str
    target_duration_s: float
    video_path: Path
    caption_path: Path
    transcript_path: Path
    timing_path: Path
    narration: tuple[NarrationCue, ...]
    equations: tuple[str, ...]
    labels: tuple[str, ...]
    prediction: dict
    reflection: dict
    completion_key: str
    sources: tuple[str, ...] = ()
    prerequisites: tuple[str, ...] = ()
    experiments: tuple[str, ...] = ()
    # Strategy fields (content_schema.STRATEGY_SPECS); empty when absent.
    explanation: dict = field(default_factory=dict)
    inquiry: dict = field(default_factory=dict)
    conclusion: dict = field(default_factory=dict)
    worked_example: dict = field(default_factory=dict)
    practice: tuple[dict, ...] = ()
    problem: dict = field(default_factory=dict)
    solution: dict = field(default_factory=dict)
    milestone: dict = field(default_factory=dict)
    mastery: dict = field(default_factory=dict)
    # Coding exercises (the optional ``code`` step of every strategy); empty when absent.
    exercises: tuple[dict, ...] = ()

    @property
    def transcript_text(self) -> str:
        return "\n\n".join(c.text for c in self.narration)

    @property
    def word_count(self) -> int:
        return sum(c.words for c in self.narration)

    def audio_path(self, cue: str) -> Path:
        return self.video_path.parents[2] / "audio" / self.part_id / f"{self.id}_{cue}.wav"


@dataclass(frozen=True)
class PartSpec:
    part_id: str
    title: str
    short_title: str
    media_edition: str
    teaching_sequence: tuple[str, ...]
    chapters: tuple[ChapterSpec, ...]
    activities: dict
    knowledge_check: dict = field(default_factory=dict)
    learning_outcomes: tuple[str, ...] = ()
    glossary: dict = field(default_factory=dict)
    next_preview: str = ""
    strategy: str = DEFAULT_STRATEGY
    driving_problem: dict = field(default_factory=dict)
    project: dict = field(default_factory=dict)

    @property
    def total_target_s(self) -> float:
        return sum(c.target_duration_s for c in self.chapters)

    def chapter(self, chapter_id: str) -> ChapterSpec:
        for ch in self.chapters:
            if ch.id == chapter_id:
                return ch
        raise KeyError(chapter_id)

    def chapter_ids(self) -> list[str]:
        return [c.id for c in self.chapters]


@lru_cache(maxsize=16)
def _load_part(part_id: str, root: str) -> PartSpec:
    return _read_part(part_id, root, _load_course(root))


def _read_part(part_id: str, root: str, course: CourseSpec, texts: dict[Path, str] | None = None) -> PartSpec:
    """Read one part of ``course`` without the cache (the authoring services read fresh).

    ``texts`` maps file paths (as this function builds them) to content used instead of the file on
    disk: change proposals validate proposed content in memory with it.
    """
    texts = texts or {}

    def read(path: Path) -> str:
        return texts[path] if path in texts else path.read_text(encoding="utf-8")

    base = Path(root)
    if part_id not in course.parts:
        raise KeyError(f"unknown course part {part_id!r}")
    content = base / "content" / part_id
    lesson = json.loads(read(content / "lesson.json"))
    if lesson["part_id"] != part_id:
        raise ValueError(f"content/{part_id}/lesson.json declares part {lesson['part_id']!r}")
    strategy = lesson.get("strategy", DEFAULT_STRATEGY)
    # The default shell (and an unknown strategy, which validate reports) needs both questions to load.
    strict = schema_strategy(strategy).id == DEFAULT_STRATEGY
    chapters = []
    for ch in lesson["chapters"]:
        narr = json.loads(read(content / "narration" / f"{ch['id']}.json"))
        if narr["chapter_id"] != ch["id"]:
            raise ValueError(f"narration file for {ch['id']} declares {narr['chapter_id']}")
        chapters.append(
            ChapterSpec(
                id=ch["id"],
                part_id=part_id,
                title=ch["title"],
                scene_class=ch["scene_class"],
                objective=ch["objective"],
                activity_id=ch["activity_id"],
                target_duration_s=float(ch["target_duration_s"]),
                video_path=base / "assets" / "video" / part_id / f"{ch['id']}.mp4",
                caption_path=base / "assets" / "captions" / part_id / f"{ch['id']}.vtt",
                transcript_path=content / "narration" / f"{ch['id']}_script.md",
                timing_path=base / "assets" / "captions" / part_id / f"{ch['id']}_timing.json",
                narration=tuple(NarrationCue(**s) for s in narr["segments"]),
                equations=tuple(narr.get("equations", ())),
                labels=tuple(narr.get("labels", ())),
                prediction=ch["prediction"] if strict else ch.get("prediction", {}),
                reflection=ch["reflection"] if strict else ch.get("reflection", {}),
                completion_key=f"{part_id}:{ch['id']}:complete",
                sources=_optional_list(ch.get("sources", ())),
                prerequisites=_optional_list(ch.get("prerequisites", ())),
                experiments=_optional_list(ch.get("experiments", ())),
                **{name: ch.get(name, {}) for name in STRATEGY_OBJECTS},
                practice=_optional_list(ch.get("practice", ())),
                exercises=_optional_list(ch.get("exercises", ())),
            )
        )
    return PartSpec(
        part_id=part_id,
        title=lesson["title"],
        short_title=lesson["short_title"],
        media_edition=lesson.get("media_edition", ""),
        teaching_sequence=tuple(lesson["teaching_sequence"]),
        chapters=tuple(chapters),
        activities=lesson["activities"],
        knowledge_check=lesson.get("knowledge_check", {}),
        learning_outcomes=tuple(lesson.get("learning_outcomes", ())),
        glossary=lesson.get("glossary", {}),
        next_preview=lesson.get("next_preview", ""),
        strategy=strategy,
        driving_problem=lesson.get("driving_problem", {}),
        project=lesson.get("project", {}),
    )


def load_part(part_id: str, root: str | Path | None = None) -> PartSpec:
    """Load one part (cached per part and resolved course root)."""
    return _load_part(part_id, str(Path(root) if root else project_root()))


def cache_clear() -> None:
    _load_course.cache_clear()
    _load_part.cache_clear()


load_part.cache_clear = cache_clear  # type: ignore[attr-defined]
