"""Engine tools: the two invocable read-only tools and descriptors of every other command.

Implementations take an explicit, resolved course root and validated arguments, reuse the engine
functions behind the command line, and return what the command would print and exit with. Engine
modules are imported inside the functions, so importing the registry stays light.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from course_kit.authoring.model import Diagnostic
from course_kit.tools.model import ERROR, OK, PROBLEMS, Param, ToolSpec


@dataclass(frozen=True)
class Outcome:
    status: str
    exit_code: int
    data: dict = field(default_factory=dict)
    diagnostics: tuple[Diagnostic, ...] = ()
    lines: tuple[str, ...] = ()


# --------------------------------------------------------------------------- implementations


def validate(root: Path) -> Outcome:
    """``course-kit validate``: the same checks, messages and exit code (``authoring.validate_project``)."""
    from course_kit.authoring import validate_project

    report = validate_project(root)
    problems = [
        {
            k: v
            for k, v in (
                ("message", d.message),
                ("file", d.file),
                ("part_id", d.part_id),
                ("chapter_id", d.chapter_id),
                ("field", d.field),
            )
            if v
        }
        for d in report.diagnostics
    ]
    return Outcome(
        OK if report.ok else PROBLEMS,
        0 if report.ok else 1,
        {"ok": report.ok, "problems": problems},
        report.diagnostics,
        tuple(report.lines()),
    )


def narration_status(root: Path, part: str, chapters: list[str]) -> Outcome:
    """``course-kit narrate status``: cue audio status per chapter (no speech model is loaded)."""
    from course_kit import narrate_cli
    from course_kit.authoring.project import read_course, read_part
    from course_kit.narration import tts

    course = read_course(root)
    spec = read_part(root, course, part)
    selected = [spec.chapter(c) for c in chapters] if chapters else list(spec.chapters)
    settings, lexicon = tts.TTSSettings.load(root), tts.Lexicon.load(root)
    rows, lines, counts = [], [], {}
    try:
        for chapter_id, row in narrate_cli._status_rows(selected, settings, lexicon):
            for _, st in row:
                counts[st] = counts.get(st, 0) + 1
            rows.append({"chapter": chapter_id, "cues": [{"cue": c, "status": s} for c, s in row]})
            lines.append(narrate_cli._status_line(chapter_id, row))
    except ValueError as exc:
        # The command stops here with a traceback after the lines printed so far (exit 1).
        diagnostic = Diagnostic("error", f"content/{part}/narration: {exc}", f"content/{part}", part)
        return Outcome(ERROR, 1, {"part": part, "chapters": rows}, (diagnostic,), tuple(lines))
    lines += narrate_cli._status_footer(counts, settings)
    data = {
        "part": part,
        "chapters": rows,
        "totals": dict(sorted(counts.items())),
        "voice": settings.voice,
        "speed": settings.speed,
        "model": settings.model_label,
    }
    return Outcome(OK, 0, data, (), tuple(lines))


# --------------------------------------------------------------------------- specs

_PART = Param(
    "part",
    "str",
    "part id; default: the course's first part, as the command line",
    choices_from="parts",
    default_from="first_part",
)
_CHAPTERS = Param(
    "chapters", "list[str]", "chapter ids of the part; default: every chapter", default=(), choices_from="chapters"
)
_QUALITY = Param("quality", "str", "render quality", default="draft", choices=("draft", "final"))
_PLANNED = (
    "runs only through an approved execution plan: course-kit tools run NAME --approve DIGEST "
    "(course_kit.orchestration)"
)
_CLI_ONLY = "not available through plans; run the command line"

INVOCABLE = (
    ToolSpec(
        name="validate",
        title="Validate the course content",
        summary="The deterministic content checks of course-kit validate: lessons, questions, narration, "
        "scenes, optional metadata and the outline.",
        cli="course-kit validate",
        implementation="course_kit.tools.builtin:validate",
        declarable=True,
    ),
    ToolSpec(
        name="narration_status",
        title="Cue audio status",
        summary="Whether each cue's audio is current, stale, missing or an instructor recording "
        "(no speech model needed).",
        parameters=(_PART, _CHAPTERS),
        cli="course-kit narrate status [--part ID] [--chapter ID ...]",
        implementation="course_kit.tools.builtin:narration_status",
        declarable=True,
    ),
)


def _descriptor(name, title, summary, cli, effects, parameters=(), requires=(), note=_PLANNED) -> ToolSpec:
    return ToolSpec(
        name, title, summary, tuple(parameters), tuple(effects), tuple(requires), cli, invocable=False, note=note
    )


DESCRIPTORS = (
    _descriptor(
        "environment_check",
        "Environment report",
        "Packages, LaTeX, codecs, fonts and narration assets of this machine.",
        "course-kit check",
        ("read", "subprocess"),
        note="imports the optional render and speech stacks and runs external programs; " + _PLANNED,
    ),
    _descriptor(
        "narration_lexicon",
        "Pronunciation report",
        "Cues whose spoken text differs from the displayed text, and unused pronunciation rules.",
        "course-kit narrate lexicon",
        ("read",),
        note="read-only but not wrapped (it exits 1 when a rule is unused); " + _PLANNED,
    ),
    _descriptor(
        "video_probe",
        "Video stream information",
        "Codec, size, frame rate and atoms of one video file.",
        "course-kit probe FILE",
        ("read",),
        (Param("file", "str", "video file", required=True),),
        requires=("render",),
        note="read-only but needs PyAV (the render extra); " + _PLANNED,
    ),
    _descriptor(
        "write_scripts",
        "Write narration scripts",
        "Regenerate content/<part>/narration/<chapter>_script.md from the content JSON.",
        "course-kit scripts [--part ID]",
        ("write:content",),
        (Param("part", "str", "default: every part", choices_from="parts"),),
    ),
    _descriptor(
        "factory_progress",
        "Factory progress report",
        "Factory steps of the course; writes docs/factory_report.md.",
        "course-kit progress [--course DIR]",
        ("read", "write:docs"),
    ),
    _descriptor(
        "extract_frames",
        "Extract video frames",
        "PNG frames at given times into build/frames.",
        "course-kit frames FILE T1 T2 ...",
        ("write:build",),
        (
            Param("file", "str", "video file", required=True),
            Param("times", "list[str]", "times in seconds", required=True),
        ),
        requires=("render",),
    ),
    _descriptor(
        "package_videos",
        "Package rendered videos",
        "Re-encode existing renders into assets/video and rebuild captions.",
        "course-kit package [--part ID] [--chapter ID ...] [--quality draft|final]",
        ("write:artifacts",),
        (_PART, _CHAPTERS, _QUALITY),
        requires=("render",),
    ),
    _descriptor(
        "render_chapters",
        "Render and package chapters",
        "Render Manim scenes, then package videos and captions into assets/.",
        "course-kit render --part ID (--chapter ID ... | --all) [--quality draft|final] [--no-package]",
        ("subprocess", "render", "write:build", "write:artifacts"),
        (_PART, _CHAPTERS, _QUALITY),
        requires=("render",),
    ),
    _descriptor(
        "narration_preview",
        "Narration preview",
        "Synthesize a short preview with a quality report.",
        "course-kit narrate preview [--part ID] [--cues CH/CUE ...] [--speed X]",
        ("synthesize", "write:build"),
        requires=("narration",),
        note=_CLI_ONLY,
    ),
    _descriptor(
        "narration_generate",
        "Generate cue audio",
        "Synthesize changed cues into assets/audio.",
        "course-kit narrate generate [--part ID] (--chapter ID ... | --all) [--cue ID ...] [--dry-run]",
        ("synthesize", "write:build", "write:artifacts"),
        (
            _PART,
            _CHAPTERS,
            Param("cues", "list[str]", "cue ids such as c03 (one chapter only); default: every cue", default=()),
            Param("overwrite_recordings", "bool", "replace instructor recordings (destructive)", default=False),
        ),
        requires=("narration",),
    ),
    _descriptor(
        "narration_setup",
        "Set up the speech model",
        "Download and verify the pinned model and voice.",
        "course-kit narrate setup",
        ("network", "synthesize"),
        requires=("narration",),
    ),
    _descriptor(
        "factory_new",
        "Create a course with the factory",
        "Scaffold a course from material and build a first chapter with the Copilot agent.",
        "course-kit new MATERIALS [COURSE_DIR]",
        ("agent", "network", "subprocess", "write:content", "git"),
        requires=("factory",),
        note=_CLI_ONLY,
    ),
    _descriptor(
        "factory_revise",
        "Revise a course with the factory",
        "Apply the author's feedback with the Copilot agent.",
        'course-kit revise "feedback"',
        ("agent", "network", "subprocess", "write:content", "git"),
        requires=("factory",),
        note=_CLI_ONLY,
    ),
    _descriptor(
        "factory_build",
        "Build a course with the factory",
        "Build every remaining chapter and part with the Copilot agent.",
        "course-kit build [--limit N]",
        ("agent", "network", "subprocess", "write:content", "write:artifacts", "git"),
        (Param("limit", "int", "build at most N more chapters"), _QUALITY),
        requires=("factory",),
    ),
)

ENGINE_TOOLS = tuple(sorted(INVOCABLE + DESCRIPTORS, key=lambda t: t.name))
