"""Authoring services: inspect, list artifacts, validate and (with approval) edit a course given its root.

Framework-independent (no Streamlit, Manim, PyAV or speech stack) and standard library only on
import; artifact and validation checks load the engine's ``narration.tts`` (NumPy) when called.

Every entry point takes an explicit course root (``$COURSE_ROOT`` and the working folder are never
consulted), reads the files afresh on each call (no cache is used or filled, except that
:func:`validate_project` clears the registry caches as ``course-kit validate`` does), and writes
nothing: no file, cache or folder is created or changed, and no subprocess is started.

The only writer is :func:`apply_proposal`: it applies a change previewed by :func:`preview_cue_text`
(replace the text of one narration cue) when given that proposal's ``digest`` as approval.

    from course_kit.authoring import inspect_course, list_artifacts, validate_project

    course = inspect_course("../my_course")
    report = list_artifacts("../my_course")
    report.counts()  # {"audio": {"current": 185}, "captions": {"current": 27}, ...}
    validate_project("../my_course").ok

    proposal = preview_cue_text("../my_course", "S01", "c02", "New narration text.")
    print(proposal.diff, proposal.introduced, proposal.impacts)  # review first
    # ... the reviewer decides; approval is the digest of the proposal they reviewed:
    if reviewer_approved:
        apply_proposal("../my_course", proposal, approve=proposal.digest)
"""

from course_kit.authoring.artifacts import list_artifacts
from course_kit.authoring.build import BuildAction, BuildPlan, BuildStatus, ChapterBuild, get_build_status, plan_build
from course_kit.authoring.fields import EDITABLE, preview_field_edit
from course_kit.authoring.model import (
    BASIS_AUDIO,
    BASIS_RENDER,
    BASIS_TEXT,
    BASIS_TIMING,
    INFERRED,
    PRESENCE,
    VERIFIED,
    AppliedProposal,
    ArtifactImpact,
    ArtifactReport,
    ArtifactStatus,
    ChapterArtifacts,
    CourseContentError,
    CourseInfo,
    CueInfo,
    CueTextProposal,
    Diagnostic,
    EnvironmentHints,
    FieldProposal,
    FieldTarget,
    LessonInfo,
    LessonPaths,
    LessonSummary,
    NotACourseError,
    PartInfo,
    ProjectInfo,
    ProposalRejected,
    ProposalTargetError,
    ProposalWriteError,
    SourceInfo,
    StaleProposalError,
    ValidationReport,
)
from course_kit.authoring.project import course_root, inspect_course, inspect_lesson, inspect_project, list_lessons
from course_kit.authoring.proposals import apply_proposal, preview_cue_text
from course_kit.authoring.validation import validate_project

__all__ = [
    "BASIS_AUDIO",
    "BASIS_RENDER",
    "BASIS_TEXT",
    "BASIS_TIMING",
    "EDITABLE",
    "INFERRED",
    "PRESENCE",
    "VERIFIED",
    "AppliedProposal",
    "BuildAction",
    "BuildPlan",
    "BuildStatus",
    "ChapterBuild",
    "ArtifactImpact",
    "ArtifactReport",
    "ArtifactStatus",
    "ChapterArtifacts",
    "CourseContentError",
    "CourseInfo",
    "CueInfo",
    "CueTextProposal",
    "Diagnostic",
    "EnvironmentHints",
    "FieldProposal",
    "FieldTarget",
    "LessonInfo",
    "LessonPaths",
    "LessonSummary",
    "NotACourseError",
    "PartInfo",
    "ProjectInfo",
    "ProposalRejected",
    "ProposalTargetError",
    "ProposalWriteError",
    "SourceInfo",
    "StaleProposalError",
    "ValidationReport",
    "apply_proposal",
    "course_root",
    "get_build_status",
    "inspect_course",
    "inspect_lesson",
    "inspect_project",
    "list_artifacts",
    "list_lessons",
    "plan_build",
    "preview_cue_text",
    "preview_field_edit",
    "validate_project",
]
