"""Incremental build planning: which generated files are stale or missing, why, and what rebuilds them.

:func:`plan_build` reads the course afresh and compares every chapter's script, cue audio, timing,
captions and video with what the engine derives from the current content (the statuses of
:func:`course_kit.authoring.list_artifacts`, including the render inputs recorded in timing files). It
lists the actions in the order the engine requires:

1. ``write_scripts`` per part whose scripts are stale or missing;
2. ``narration_generate`` for synthesized cues whose audio is stale (and missing cues of parts that use
   synthesis), never for instructor recordings;
3. ``render_chapters`` (which also re-packages) for chapters whose timing is stale, missing or invalid,
   whose video is missing, or whose cue audio is regenerated; or only ``package_videos`` when the
   render output for that quality is still current in ``build/``.

Nothing is run or written here. A part that cannot be loaded is listed as *blocked*; the others are
still planned. A video whose freshness cannot be established (no render inputs were
recorded) is listed as *unverified* and rebuilt only on request. A chapter whose instructor recording
no longer matches its rendered text is *blocked*: it needs a new recording first.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from course_kit.authoring import artifacts
from course_kit.authoring.model import ChapterArtifacts, CourseContentError
from course_kit.authoring.project import course_root, read_course, read_part

Root = str | os.PathLike
QUALITY_FOLDERS = {"draft": "480p15", "final": "1080p30"}


@dataclass(frozen=True)
class BuildAction:
    tool: str
    arguments: dict
    part_id: str
    chapter_id: str
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class ChapterBuild:
    part_id: str
    chapter_id: str
    artifacts: ChapterArtifacts
    quality: str
    actions: tuple[str, ...]  # tools planned for this chapter
    reusable: tuple[str, ...]  # artifact paths (relative) that stay as they are
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class BuildPlan:
    root: Path
    chapters: tuple[ChapterBuild, ...]
    actions: tuple[BuildAction, ...]
    unverified: tuple[str, ...] = ()  # chapters whose video freshness is unknown (not rebuilt)
    blocked: tuple[str, ...] = ()  # chapters that need an instructor recording first
    include_unverified: bool = False

    @property
    def up_to_date(self) -> bool:
        return not self.actions

    def to_calls(self) -> list[tuple[str, dict]]:
        """``(tool, arguments)`` for :func:`course_kit.orchestration.plan_tools`."""
        return [(a.tool, dict(a.arguments)) for a in self.actions]

    def lines(self) -> list[str]:
        out = []
        for a in self.actions:
            where = f"{a.part_id}/{a.chapter_id}" if a.chapter_id else a.part_id
            out.append(f"{a.tool:<18} {where:<16} {'; '.join(a.reasons)}")
        out += [f"unverified         {c}  video freshness unknown (rendered before render inputs were recorded)"
                for c in self.unverified]  # fmt: skip
        out += [f"blocked            {c}" for c in self.blocked]
        reusable = sum(len(c.reusable) for c in self.chapters)
        out.append(
            f"{len(self.actions)} action(s); {reusable} file(s) reusable"
            + (f"; {len(self.unverified)} unverified video(s)" if self.unverified else "")
            + (f"; {len(self.blocked)} blocked chapter(s)" if self.blocked else "")
        )
        return out


@dataclass(frozen=True)
class BuildStatus:
    root: Path
    counts: dict
    actions: int
    unverified: int
    blocked: int
    by_chapter: dict = field(default_factory=dict)


def _render_output_current(root: Path, ch, quality: str) -> bool:
    """Whether ``build/`` still holds this chapter's render for ``quality`` with a current timing file."""
    folder = QUALITY_FOLDERS[quality]
    video = root / "build" / "media" / "videos" / ch.part_id / folder / f"{ch.scene_class}.mp4"
    timing = root / "build" / "timings" / folder / f"{ch.id}.json"
    if not (video.is_file() and timing.is_file()):
        return False
    try:
        return not artifacts.timing_mismatches(ch, artifacts.read_timing(timing))
    except (OSError, ValueError):
        return False


def _rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def plan_build(
    root: Root,
    *,
    parts: list[str] | None = None,
    chapters: list[str] | None = None,
    quality: str | None = None,
    include_unverified: bool = False,
) -> BuildPlan:
    """The actions that bring the selected chapters' generated files up to date (nothing runs).

    ``quality``: render quality; default: the quality recorded in each chapter's timing file, else draft.
    """
    from course_kit.narration import tts

    if quality not in (None, "draft", "final"):
        raise ValueError(f"quality must be draft or final (found {quality!r})")
    root = course_root(root)
    course = read_course(root)
    unknown = [p for p in parts or () if p not in course.parts]
    if unknown:
        raise KeyError(f"unknown part(s): {', '.join(unknown)}")
    settings, lexicon, problem = artifacts.narration_inputs(root)
    script_parts: dict[str, list[str]] = {}
    chapter_actions: list[BuildAction] = []
    builds, unverified, blocked = [], [], []
    loaded = []
    for part_id in course.parts:
        if parts and part_id not in parts:
            continue
        try:
            loaded.append(read_part(root, course, part_id))
        except CourseContentError as exc:
            blocked.append(f"{part_id}: the part cannot be loaded ({exc}); fix its content first")
    for part in loaded:
        if parts and part.part_id not in parts:
            continue
        synthesized = bool(tts.load_manifest(tts.manifest_path(root / "assets" / "audio" / part.part_id))["segments"])
        for ch in part.chapters:
            if chapters and ch.id not in chapters:
                continue
            status = artifacts.chapter_artifacts(ch, settings, lexicon, problem)
            q = quality or (status.quality if status.quality in QUALITY_FOLDERS else "draft")
            planned, notes, reusable = [], [], []
            if status.script.status != "current":
                script_parts.setdefault(part.part_id, []).append(f"{ch.id} script {status.script.status}")
                planned.append("write_scripts")
            else:
                reusable.append(_rel(root, status.script.path))
            cues = [a.cue for a in status.audio if a.status == "stale" or (a.status == "missing" and synthesized)]
            invalid_audio = [a.cue for a in status.audio if a.status == "invalid"]
            if invalid_audio:
                notes.append(f"cue audio cannot be checked ({status.audio[0].detail or problem})")
            reusable += [_rel(root, a.path) for a in status.audio if a.status in ("current", "recording")]
            if cues:
                args = {"part": part.part_id, "chapters": [ch.id]}
                if len(cues) < len(status.audio):
                    args["cues"] = cues
                reason = f"cue audio {', '.join(cues)} stale or missing"
                chapter_actions.append(BuildAction("narration_generate", args, part.part_id, ch.id, (reason,)))
                planned.append("narration_generate")
            # A rendered text that no longer matches an instructor recording needs a new recording.
            recorded = {a.cue for a in status.audio if a.status == "recording"}
            text_changed = [c for c in recorded if f"cue {c}: narration text changed" in status.timing.detail]
            reasons = []
            if status.timing.status in ("missing", "invalid", "stale"):
                detail = (
                    f": {status.timing.detail}" if status.timing.detail and status.timing.status != "missing" else ""
                )
                reasons.append(f"timing {status.timing.status}{detail}")
            if status.video.status == "missing":
                reasons.append("video missing")
            if cues and status.timing.status != "missing":
                reasons.append("cue audio is regenerated")
            if not reasons and status.video.status == "present" and status.timing.status == "current":
                if include_unverified:
                    reasons.append("video freshness unknown (no render inputs recorded)")
                else:
                    unverified.append(f"{part.part_id}/{ch.id}")
            if text_changed:
                blocked.append(
                    f"{part.part_id}/{ch.id}: re-record {', '.join(sorted(text_changed))} (instructor recording of "
                    "text that changed) before rendering"
                )
                reasons = []
            if reasons:
                tool = "render_chapters"
                if (
                    not cues
                    and status.timing.status == "current"
                    and status.video.status == "missing"
                    and _render_output_current(root, ch, q)
                ):
                    tool = "package_videos"
                args = {"part": part.part_id, "chapters": [ch.id], "quality": q}
                chapter_actions.append(BuildAction(tool, args, part.part_id, ch.id, tuple(reasons)))
                planned.append(tool)
            elif status.captions.status in ("stale", "present") and status.timing.status == "current":
                if _render_output_current(root, ch, q):
                    args = {"part": part.part_id, "chapters": [ch.id], "quality": q}
                    reason = f"captions {status.captions.status}"
                    chapter_actions.append(BuildAction("package_videos", args, part.part_id, ch.id, (reason,)))
                    planned.append("package_videos")
                else:
                    args = {"part": part.part_id, "chapters": [ch.id], "quality": q}
                    reason = f"captions {status.captions.status} and no current render in build/"
                    chapter_actions.append(BuildAction("render_chapters", args, part.part_id, ch.id, (reason,)))
                    planned.append("render_chapters")
            if not {"render_chapters", "package_videos"} & set(planned):
                reusable += [_rel(root, a.path) for a in (status.timing, status.captions, status.video)
                             if a.status == "current"]  # fmt: skip
            builds.append(ChapterBuild(part.part_id, ch.id, status, q, tuple(planned), tuple(reusable), tuple(notes)))
    script_actions = [
        BuildAction("write_scripts", {"part": pid}, pid, "", tuple(reasons)) for pid, reasons in script_parts.items()
    ]
    ordered = script_actions + [a for a in chapter_actions if a.tool == "narration_generate"]
    ordered += [a for a in chapter_actions if a.tool != "narration_generate"]
    return BuildPlan(root, tuple(builds), tuple(ordered), tuple(unverified), tuple(blocked), include_unverified)


def get_build_status(root: Root) -> BuildStatus:
    """Counts of every generated file by kind and status, and the pending actions per chapter."""
    root = course_root(root)
    plan = plan_build(root)
    counts: dict[str, dict[str, int]] = {}
    by_chapter = {}
    for b in plan.chapters:
        for a in b.artifacts.items:
            counts.setdefault(a.kind, {}).setdefault(a.status, 0)
            counts[a.kind][a.status] += 1
        by_chapter[b.chapter_id] = b.actions
    return BuildStatus(
        root,
        {k: dict(sorted(v.items())) for k, v in counts.items()},
        len(plan.actions),
        len(plan.unverified),
        len(plan.blocked),
        by_chapter,
    )
