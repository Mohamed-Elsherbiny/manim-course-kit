"""Result types of the read-only authoring services (frozen dataclasses, no behavior).

Nested JSON values (questions, glossary, knowledge check, ...) are plain ``dict``/``list`` objects
read for this call only: changing them affects nothing else.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path


class NotACourseError(FileNotFoundError):
    """The given root has no ``content/course.json``."""


class CourseContentError(ValueError):
    """A content file cannot be loaded; ``file`` is its path relative to the course root."""

    def __init__(self, file: str, message: str):
        super().__init__(f"{file}: {message}")
        self.file = file


# --------------------------------------------------------------------------- project and course


@dataclass(frozen=True)
class EnvironmentHints:
    """What the course folder contains around its content (presence only; nothing is run)."""

    pyproject: bool
    lock: bool
    venv: bool
    animations: bool
    sources: bool
    outline: bool
    # ``[tool.uv.sources] course-kit`` of the course's pyproject.toml (empty when absent).
    engine_source: dict = field(default_factory=dict)
    # Its ``path`` resolved against the course root, when it is a path source.
    engine_path: Path | None = None
    engine_path_exists: bool = False


@dataclass(frozen=True)
class ProjectInfo:
    root: Path
    course_id: str
    title: str
    language: str
    schema_version: object
    parts: dict[str, str]
    git_root: Path | None
    environment: EnvironmentHints
    engine_version: str

    @property
    def is_git_repository(self) -> bool:
        return self.git_root is not None


@dataclass(frozen=True)
class PartInfo:
    """One part (``lesson.json``). When it cannot be loaded, only ``part_id``, ``label`` and ``error`` are set."""

    part_id: str
    label: str
    title: str = ""
    short_title: str = ""
    media_edition: str = ""
    strategy: str = ""
    teaching_sequence: tuple[str, ...] = ()
    learning_outcomes: tuple[str, ...] = ()
    glossary: dict = field(default_factory=dict)
    next_preview: str = ""
    knowledge_check: dict = field(default_factory=dict)
    chapter_ids: tuple[str, ...] = ()
    activity_ids: tuple[str, ...] = ()
    total_target_s: float = 0.0
    defaulted: tuple[str, ...] = ()
    error: str = ""
    driving_problem: dict = field(default_factory=dict)
    project: dict = field(default_factory=dict)


@dataclass(frozen=True)
class CourseInfo:
    root: Path
    course_id: str
    title: str
    page_title: str
    page_icon: str
    language: str
    attribution: str
    data_note: str
    runtime_modules: tuple[str, ...]
    narration_preview: dict
    schema_version: object
    defaulted: tuple[str, ...]
    parts: tuple[PartInfo, ...]


# --------------------------------------------------------------------------- lessons (chapters)


@dataclass(frozen=True)
class CueInfo:
    cue: str
    beat: str
    text: str
    words: int


@dataclass(frozen=True)
class SourceInfo:
    """One chapter ``sources`` entry: ``path`` is ``None`` and ``problem`` is set when it is unsafe."""

    ref: str
    path: Path | None
    exists: bool
    problem: str = ""


@dataclass(frozen=True)
class LessonPaths:
    lesson: Path
    narration: Path
    script: Path
    video: Path
    captions: Path
    timing: Path
    audio_dir: Path


@dataclass(frozen=True)
class LessonSummary:
    """A lesson is one chapter: one video, one activity, one page whose steps follow the part's strategy."""

    part_id: str
    chapter_id: str
    title: str
    position: int
    index_in_part: int
    scene_class: str
    activity_id: str
    target_duration_s: float
    cues: int
    words: int


@dataclass(frozen=True)
class LessonInfo(LessonSummary):
    objective: str
    prediction: dict
    reflection: dict
    narration: tuple[CueInfo, ...]
    equations: tuple[str, ...]
    labels: tuple[str, ...]
    sources: tuple[SourceInfo, ...]
    prerequisites: tuple[str, ...]
    experiments: tuple[str, ...]
    completion_key: str
    defaulted: tuple[str, ...]
    paths: LessonPaths
    # The part's pedagogical strategy, the labels of this page's steps and the strategy fields.
    strategy: str = "pwer"
    steps: tuple[str, ...] = ()
    explanation: dict = field(default_factory=dict)
    inquiry: dict = field(default_factory=dict)
    conclusion: dict = field(default_factory=dict)
    worked_example: dict = field(default_factory=dict)
    problem: dict = field(default_factory=dict)
    solution: dict = field(default_factory=dict)
    milestone: dict = field(default_factory=dict)
    mastery: dict = field(default_factory=dict)
    practice: tuple[dict, ...] = ()
    exercises: tuple[dict, ...] = ()


# --------------------------------------------------------------------------- artifacts

# How a status was established:
VERIFIED = "verified"  # the file was compared with what the engine derives from the current content
INFERRED = "inferred"  # derived from another verified artifact (a video packaged with a stale timing file)
PRESENCE = "presence"  # only the file's existence is known (or that it is missing)


@dataclass(frozen=True)
class ArtifactStatus:
    """``kind``: script, timing, captions, video or audio. ``status``: current, stale, missing,
    invalid, present (exists, freshness cannot be checked) or recording (instructor audio)."""

    kind: str
    path: Path
    status: str
    evidence: str
    detail: str = ""
    cue: str = ""


@dataclass(frozen=True)
class ChapterArtifacts:
    part_id: str
    chapter_id: str
    script: ArtifactStatus
    timing: ArtifactStatus
    captions: ArtifactStatus
    video: ArtifactStatus
    audio: tuple[ArtifactStatus, ...]
    quality: str = ""

    @property
    def items(self) -> tuple[ArtifactStatus, ...]:
        return (self.script, self.timing, self.captions, self.video, *self.audio)


@dataclass(frozen=True)
class ArtifactReport:
    root: Path
    chapters: tuple[ChapterArtifacts, ...]

    def counts(self) -> dict[str, dict[str, int]]:
        """Kind -> status -> number of files (audio counted per cue)."""
        counts: dict[str, Counter] = {}
        for ch in self.chapters:
            for a in ch.items:
                counts.setdefault(a.kind, Counter())[a.status] += 1
        return {kind: dict(sorted(c.items())) for kind, c in counts.items()}

    def chapter(self, chapter_id: str) -> ChapterArtifacts:
        for ch in self.chapters:
            if ch.chapter_id == chapter_id:
                return ch
        raise KeyError(chapter_id)


# --------------------------------------------------------------------------- validation


@dataclass(frozen=True)
class Diagnostic:
    """One ``course-kit validate`` problem. ``message`` is the exact line the command prints;
    ``file`` is relative to the course root (``/`` separators; a part folder when the part cannot load)."""

    severity: str
    message: str
    file: str = ""
    part_id: str = ""
    chapter_id: str = ""
    field: str = ""


@dataclass(frozen=True)
class ValidationReport:
    root: Path
    diagnostics: tuple[Diagnostic, ...]

    @property
    def ok(self) -> bool:
        return not self.diagnostics

    def lines(self) -> list[str]:
        """What ``course-kit validate`` prints for the same course."""
        lines = [d.message for d in self.diagnostics]
        return [*lines, "content OK" if self.ok else f"{len(lines)} content problem(s)"]


# --------------------------------------------------------------------------- change proposals


class ProposalTargetError(KeyError):
    """The chapter or cue does not name exactly one narration segment inside the course."""

    def __str__(self) -> str:
        return str(self.args[0]) if self.args else ""


class ProposalRejected(ValueError):
    """``apply_proposal`` refused the proposal; nothing was written."""


class StaleProposalError(ProposalRejected):
    """The target file or target changed since the preview; preview again and approve the new digest."""


class ProposalWriteError(OSError):
    """Replacing the file failed; ``written`` is ``False`` and the original file is intact."""

    written = False


# What an expected impact rests on:
BASIS_TEXT = "text"  # follows from the proposed text and the files that exist now
BASIS_AUDIO = "audio"  # depends on cue audio not yet produced (synthesis or a new recording)
BASIS_TIMING = "timing"  # depends on the cue timing of a re-render
BASIS_RENDER = "render"  # depends on a re-render and re-package of the video


@dataclass(frozen=True)
class ArtifactImpact:
    """One artifact of the edited chapter: its status now and the status :func:`list_artifacts` will
    report right after the proposal is applied (``before``/``after`` with their evidence)."""

    kind: str
    path: Path
    before: str
    before_evidence: str
    after: str
    after_evidence: str
    basis: str
    detail: str
    action: str = ""
    cue: str = ""

    @property
    def changes(self) -> bool:
        return (self.before, self.before_evidence) != (self.after, self.after_evidence)

    @property
    def established(self) -> bool:
        """Whether the impact follows from the proposed text alone (``basis == "text"``)."""
        return self.basis == BASIS_TEXT


@dataclass(frozen=True)
class CueTextProposal:
    """A previewed replacement of one narration cue's text.

    ``digest`` approves exactly one file change: ``file`` with content ``base_sha256`` replaced by
    ``after_content`` (``after_sha256``), for this root, chapter, cue and old and new text. The diff,
    diagnostics and impacts are a review aid; :func:`apply_proposal` recomputes them from fresh reads.
    ``introduced`` holds the problems the proposal would add (they block it), including checks of
    the text itself; ``resolved`` and ``preexisting`` are for information. ``after_text`` is the
    replacement as given: a string in every valid proposal; any other value makes the proposal
    invalid (no edit: ``after_content`` is the current file, no diff, no impacts).
    ``follow_up`` lists commands in the order they must run (they are never run here).
    """

    root: Path
    file: Path
    file_rel: str
    part_id: str
    chapter_id: str
    cue: str
    segment_index: int
    before_text: str
    after_text: object
    base_sha256: str
    after_sha256: str
    after_content: bytes
    diff: str
    introduced: tuple[Diagnostic, ...]
    resolved: tuple[Diagnostic, ...]
    preexisting: tuple[Diagnostic, ...]
    impacts: tuple[ArtifactImpact, ...]
    impacts_error: str
    notes: tuple[str, ...]
    follow_up: tuple[str, ...]
    digest: str
    operation: str = "replace_cue_text"

    @property
    def valid(self) -> bool:
        return not self.introduced


@dataclass(frozen=True)
class FieldTarget:
    """One editable content field: ``level`` is ``course``, ``part`` (needs ``part_id``) or ``chapter``
    (needs ``chapter_id``); ``field`` is one of :data:`course_kit.authoring.fields.EDITABLE` for that level."""

    level: str
    field: str
    part_id: str = ""
    chapter_id: str = ""


@dataclass(frozen=True)
class FieldProposal:
    """A previewed change of one field of ``course.json`` or ``lesson.json`` (same review model as
    :class:`CueTextProposal`). ``before_present`` is false when the optional field is absent and the
    edit adds it. ``after_value`` is the value as given; a value of the wrong kind makes the proposal
    invalid (no edit, no diff, no impacts). ``impacts`` lists the generated files whose status changes."""

    root: Path
    file: Path
    file_rel: str
    target: FieldTarget
    part_id: str
    chapter_id: str
    json_path: tuple
    before_present: bool
    before_value: object
    after_value: object
    base_sha256: str
    after_sha256: str
    after_content: bytes
    diff: str
    introduced: tuple[Diagnostic, ...]
    resolved: tuple[Diagnostic, ...]
    preexisting: tuple[Diagnostic, ...]
    impacts: tuple[ArtifactImpact, ...]
    impacts_error: str
    notes: tuple[str, ...]
    follow_up: tuple[str, ...]
    digest: str
    operation: str = "edit_field"

    @property
    def valid(self) -> bool:
        return not self.introduced


@dataclass(frozen=True)
class AppliedProposal:
    """The outcome once the file was replaced (``written`` is always ``True``).

    ``verified`` is ``False`` when re-reading the file did not give the approved content
    (``problems`` says why); ``previous_content`` allows restoring the file. ``artifacts`` is the
    edited chapter's status (``None`` with ``artifacts_error`` when it could not be computed).
    ``impacts`` were recomputed just before the write; ``impacts_changed`` tells whether they
    differ from the previewed ones. For a field edit, ``artifacts`` is the chapter's status for a
    chapter field and ``None`` otherwise.
    """

    proposal: CueTextProposal | FieldProposal
    file: Path
    written: bool
    verified: bool
    problems: tuple[str, ...]
    previous_sha256: str
    new_sha256: str
    previous_content: bytes
    impacts: tuple[ArtifactImpact, ...]
    impacts_changed: bool
    artifacts: ChapterArtifacts | None
    artifacts_error: str = ""
