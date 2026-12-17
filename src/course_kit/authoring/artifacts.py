"""Status of a course's generated files, compared with what the engine derives from the current content.

The comparisons here are the ones ``scripts/check_downstream.py`` runs on real courses: a script
equals :func:`course_kit.scripts_md.chapter_script`, a caption file equals
:func:`course_kit.video.package.build_vtt` of its timing file, timing cues equal the narration cues,
and cue audio is current when its manifest key equals the key of the current spoken text and settings
(:func:`course_kit.narration.tts.segment_status`). Nothing is written, rendered or synthesized.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from course_kit.authoring.model import (
    INFERRED,
    PRESENCE,
    VERIFIED,
    ArtifactReport,
    ArtifactStatus,
    ChapterArtifacts,
)
from course_kit.authoring.project import Root, course_root, read_parts
from course_kit.registry import ChapterSpec
from course_kit.scripts_md import chapter_script
from course_kit.video.package import build_vtt

# Keys every packaged timing file has had since the first course (the downstream contract check).
REQUIRED_TIMING_KEYS = frozenset(
    {"chapter_id", "part_id", "scene_class", "duration", "narrated", "audio_sources", "cues"}
)
# Timing files store the cue audio duration rounded to milliseconds.
DURATION_TOLERANCE_S = 0.0015


@dataclass(frozen=True)
class Mismatch:
    """Why a timing file does not match the chapter. ``code``: keys, cues, text, identity or audio."""

    code: str
    message: str


def script_status(ch: ChapterSpec) -> ArtifactStatus:
    path = ch.transcript_path
    if not path.exists():
        return ArtifactStatus("script", path, "missing", PRESENCE, f"run course-kit scripts --part {ch.part_id}")
    try:
        expected = chapter_script(ch)
    except (KeyError, TypeError, AttributeError, IndexError, ValueError) as exc:
        detail = f"cannot be generated from the chapter content ({type(exc).__name__}: {exc}); run course-kit validate"
        return ArtifactStatus("script", path, "invalid", PRESENCE, detail)
    if path.read_text(encoding="utf-8") != expected:
        return ArtifactStatus("script", path, "stale", VERIFIED, "differs from the generated script")
    return ArtifactStatus("script", path, "current", VERIFIED)


def read_timing(path: Path) -> dict:
    """The packaged timing JSON; ``ValueError`` when it is not a JSON object."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("the timing file is not a JSON object")
    return data


def _cue_list(timing: dict) -> list[dict] | None:
    cues = timing.get("cues", [])
    return cues if isinstance(cues, list) and all(isinstance(c, dict) for c in cues) else None


def timing_mismatches(ch: ChapterSpec, timing: dict) -> list[Mismatch]:
    """Differences between a timing file and the chapter's current narration and cue audio (empty: none)."""
    from course_kit.narration.tts import wav_duration

    found = []
    missing = REQUIRED_TIMING_KEYS - set(timing)
    if missing:
        found.append(Mismatch("keys", f"timing file lacks {sorted(missing)}"))
    for key, expected in (("chapter_id", ch.id), ("part_id", ch.part_id), ("scene_class", ch.scene_class)):
        if key in timing and timing[key] != expected:
            found.append(Mismatch("identity", f"timing {key} is {timing[key]!r}, the chapter has {expected!r}"))
    cues = _cue_list(timing)
    if cues is None or [c.get("cue") for c in cues] != [c.cue for c in ch.narration]:
        return [*found, Mismatch("cues", "timing cues differ from the narration cues")]
    for rendered, cue in zip(cues, ch.narration, strict=True):
        if rendered.get("text") != cue.text:
            found.append(Mismatch("text", f"cue {cue.cue}: narration text changed since the render"))
        path = ch.audio_path(cue.cue)
        if bool(rendered.get("audio")) != path.exists():
            now = "exists" if path.exists() else "is missing"
            found.append(
                Mismatch("audio", f"cue {cue.cue}: rendered with audio={rendered.get('audio')}, audio now {now}")
            )
        elif path.exists():
            try:
                duration = wav_duration(path)
            except Exception as exc:  # an unreadable WAV is a difference, whatever the reader raises
                found.append(Mismatch("audio", f"cue {cue.cue}: audio cannot be read ({exc})"))
                continue
            rendered_s = rendered.get("audio_duration_s")
            if not isinstance(rendered_s, int | float) or abs(rendered_s - duration) > DURATION_TOLERANCE_S:
                found.append(
                    Mismatch("audio", f"cue {cue.cue}: rendered with {rendered_s} s of audio, now {duration:.3f} s")
                )
    changed = render_inputs_changed(ch, timing)
    if changed:
        shown = ", ".join(changed[:5]) + (f" and {len(changed) - 5} more" if len(changed) > 5 else "")
        found.append(Mismatch("inputs", f"render inputs changed since the render: {shown}"))
    return found


def render_inputs_changed(ch: ChapterSpec, timing: dict) -> list[str] | None:
    """Recorded render inputs (scene, course modules, data) that changed; ``None`` when not recorded."""
    from course_kit.storyboard import board_path, load_storyboard
    from course_kit.video.inputs import changed_inputs

    root = ch.video_path.parents[3]
    inputs = timing.get("inputs")
    changes = changed_inputs(root, inputs)
    board = board_path(ch)
    if not (root / board).exists() or changes:
        return changes
    if changes is None or board.as_posix() not in inputs["files"]:
        return [board.as_posix()]
    # A formerly missing optional layer is now available.
    assets = []
    try:
        load_storyboard(root, ch, assets.append)
    except (ValueError, OSError):
        return [board.as_posix()]
    return [p.relative_to(root).as_posix() for p in assets if p.relative_to(root).as_posix() not in inputs["files"]]


def rebuilt_captions(timing: dict) -> str | None:
    """The captions ``course-kit package`` writes for this timing file (``None`` if its cues are malformed)."""
    try:
        return build_vtt(timing.get("cues", []))
    except (KeyError, TypeError, ValueError, AttributeError, ZeroDivisionError):
        return None


def captions_match(ch: ChapterSpec, timing: dict) -> bool:
    rebuilt = rebuilt_captions(timing)
    return rebuilt is not None and ch.caption_path.read_text(encoding="utf-8") == rebuilt


def audio_statuses(ch: ChapterSpec, settings, lexicon, problem: str = "") -> tuple[ArtifactStatus, ...]:
    """One status per narration cue. ``settings``/``lexicon`` are ``None`` (and ``problem`` says why)
    when the narration settings cannot be loaded; existing audio is then ``invalid``."""
    from course_kit.narration import tts

    segments = None
    if settings is not None:
        try:
            segments = {s.cue: s for s in tts.chapter_segments(ch, settings, lexicon)}
            manifest = tts.load_manifest(tts.manifest_path(ch.audio_path("c01").parent))
        except (OSError, ValueError, KeyError) as exc:
            segments, problem = None, str(exc)
    result = []
    for cue in ch.narration:
        path = ch.audio_path(cue.cue)
        if not path.exists():
            result.append(ArtifactStatus("audio", path, "missing", PRESENCE, cue=cue.cue))
            continue
        if segments is None:
            result.append(ArtifactStatus("audio", path, "invalid", PRESENCE, problem, cue.cue))
            continue
        status = tts.segment_status(segments[cue.cue], manifest)
        if status == "recording":
            detail, evidence = "instructor recording (not in the manifest); not compared with the text", PRESENCE
        elif status == "stale":
            detail, evidence = (
                "synthesized from other text or speech settings; "
                f"run course-kit narrate generate --part {ch.part_id} --chapter {ch.id}",
                VERIFIED,
            )
        else:
            detail, evidence = "manifest key matches the current text and settings", VERIFIED
        result.append(ArtifactStatus("audio", path, status, evidence, detail, cue.cue))
    return tuple(result)


def chapter_artifacts(ch: ChapterSpec, settings, lexicon, problem: str = "") -> ChapterArtifacts:
    render = f"course-kit render --part {ch.part_id} --chapter {ch.id}"
    timing, quality = None, ""
    if not ch.timing_path.exists():
        timing_status = ArtifactStatus("timing", ch.timing_path, "missing", PRESENCE, render)
    else:
        try:
            timing = read_timing(ch.timing_path)
        except (OSError, ValueError) as exc:
            timing_status = ArtifactStatus("timing", ch.timing_path, "invalid", VERIFIED, str(exc))
        else:
            quality = timing.get("quality", "") if isinstance(timing.get("quality"), str) else ""
            found = timing_mismatches(ch, timing)
            status = "invalid" if any(m.code == "keys" for m in found) else "stale" if found else "current"
            detail = "; ".join(m.message for m in found)
            timing_status = ArtifactStatus("timing", ch.timing_path, status, VERIFIED, detail)

    if not ch.caption_path.exists():
        captions = ArtifactStatus("captions", ch.caption_path, "missing", PRESENCE, render)
    elif timing is None:
        captions = ArtifactStatus("captions", ch.caption_path, "present", PRESENCE, "no readable timing file")
    elif not captions_match(ch, timing):
        captions = ArtifactStatus(
            "captions", ch.caption_path, "stale", VERIFIED, "differs from captions rebuilt from timing"
        )
    elif timing_status.status == "stale":
        captions = ArtifactStatus("captions", ch.caption_path, "stale", INFERRED, "built from a stale timing file")
    elif timing_status.status == "invalid":
        captions = ArtifactStatus("captions", ch.caption_path, "present", PRESENCE, "the timing file is incomplete")
    else:
        captions = ArtifactStatus("captions", ch.caption_path, "current", VERIFIED)

    if not ch.video_path.exists():
        video = ArtifactStatus("video", ch.video_path, "missing", PRESENCE, render)
    elif timing_status.status == "stale":
        video = ArtifactStatus("video", ch.video_path, "stale", INFERRED, "packaged with a stale timing file")
    elif timing_status.status == "current":
        if render_inputs_changed(ch, timing) is not None:
            detail = "packaged with a current timing file whose recorded render inputs are unchanged"
            video = ArtifactStatus("video", ch.video_path, "current", INFERRED, detail)
        else:
            detail = "its timing file is current; no render inputs recorded, so scene and data edits are not seen"
            video = ArtifactStatus("video", ch.video_path, "present", PRESENCE, detail)
    else:
        video = ArtifactStatus("video", ch.video_path, "present", PRESENCE, "no readable timing file")

    return ChapterArtifacts(
        part_id=ch.part_id,
        chapter_id=ch.id,
        script=script_status(ch),
        timing=timing_status,
        captions=captions,
        video=video,
        audio=audio_statuses(ch, settings, lexicon, problem),
        quality=quality,
    )


def narration_inputs(root: Path) -> tuple[object, object, str]:
    """``(settings, lexicon, "")``, or ``(None, None, problem)`` when they cannot be loaded."""
    from course_kit.narration import tts

    try:
        return tts.TTSSettings.load(root), tts.Lexicon.load(root), ""
    except (OSError, ValueError, KeyError) as exc:
        return None, None, f"narration settings: {exc}"


def list_artifacts(root: Root) -> ArtifactReport:
    """Script, timing, captions, video and per-cue audio status of every chapter, in course order."""
    root = course_root(root)
    _, parts = read_parts(root)
    settings, lexicon, problem = narration_inputs(root)
    chapters = [chapter_artifacts(ch, settings, lexicon, problem) for part in parts for ch in part.chapters]
    return ArtifactReport(root, tuple(chapters))
