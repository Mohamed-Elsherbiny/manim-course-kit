"""Validated change proposals: replace the text of one narration cue (preview, then approved apply).

:func:`preview_cue_text` reads the course afresh, builds the edited narration file in memory,
validates the whole course with that content (the checks of ``course-kit validate``, without the
registry caches) and predicts the artifact statuses after the edit. It writes nothing.

:func:`apply_proposal` needs the proposal's ``digest`` as approval of that exact file change. It
recomputes the target, the edit, the validation and the impacts from fresh reads, refuses stale,
tampered or invalid proposals before writing, and replaces the one file atomically after a
last-minute staleness check. There is no lock: a write by another program between that check and the
replacement would be overwritten.
"""

from __future__ import annotations

import copy
import difflib
import hashlib
import json
import os
import tempfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from course_kit.authoring import artifacts
from course_kit.authoring._jsonspan import value_span
from course_kit.authoring.model import (
    BASIS_AUDIO,
    BASIS_RENDER,
    BASIS_TEXT,
    BASIS_TIMING,
    AppliedProposal,
    ArtifactImpact,
    ArtifactStatus,
    CourseContentError,
    CueTextProposal,
    Diagnostic,
    FieldProposal,
    ProposalRejected,
    ProposalTargetError,
    ProposalWriteError,
    StaleProposalError,
)
from course_kit.authoring.project import Root, course_root, read_course
from course_kit.registry import ChapterSpec, CourseSpec, _read_course, _read_part, cache_clear


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class _Target:
    part_id: str
    chapter_id: str
    cue: str
    file: Path
    file_rel: str
    raw: bytes
    text: str
    data: dict
    segment_index: int


def _read_json_file(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def _chapter_part(root: Path, course: CourseSpec, chapter_id: str) -> str:
    """The part whose readable ``lesson.json`` (inside ``root``) lists ``chapter_id`` exactly once overall.

    Chapters are found in every readable ``lesson.json`` (an unreadable part is a pre-existing
    problem that ``validate`` reports; its chapters cannot be matched).
    """
    parts, outside = [], []
    for part_id in course.parts:
        lesson_file = root / "content" / part_id / "lesson.json"
        if not lesson_file.resolve().is_relative_to(root):
            outside.append(part_id)
            continue
        try:
            lesson = _read_json_file(lesson_file)
        except (OSError, ValueError):
            continue
        chapters = lesson.get("chapters") if isinstance(lesson, dict) else None
        if isinstance(chapters, list):
            count = sum(1 for ch in chapters if isinstance(ch, dict) and ch.get("id") == chapter_id)
            parts += [part_id] * count
    if not parts:
        skipped = f"; parts resolving outside the course were not searched: {', '.join(outside)}" if outside else ""
        raise ProposalTargetError(f"no chapter {chapter_id!r} in {root}{skipped}")
    if len(parts) > 1:
        raise ProposalTargetError(f"chapter id {chapter_id!r} is used {len(parts)} times ({', '.join(parts)})")
    return parts[0]


def _resolve_target(root: Path, course: CourseSpec, chapter_id: str, cue: str) -> _Target:
    """The one narration segment named by ``chapter_id`` and ``cue``, inside ``root``."""
    if not isinstance(chapter_id, str) or not isinstance(cue, str):
        raise TypeError("chapter_id and cue must be strings")
    part_id = _chapter_part(root, course, chapter_id)
    file = _registry_path(root, part_id, chapter_id)
    resolved = file.resolve()
    if not resolved.is_relative_to(root):
        raise ProposalTargetError(f"the narration file of {chapter_id!r} resolves outside the course ({resolved})")
    if not resolved.is_file():
        raise ProposalTargetError(f"no narration file {file.relative_to(root).as_posix()}")
    rel = resolved.relative_to(root).as_posix()
    raw = resolved.read_bytes()
    try:
        text = raw.decode("utf-8")
        data = json.loads(text)
    except ValueError as exc:
        raise CourseContentError(rel, f"cannot be read as UTF-8 JSON ({exc})") from exc
    segments = data.get("segments") if isinstance(data, dict) else None
    if not isinstance(segments, list):
        raise CourseContentError(rel, "has no 'segments' list")
    found = [i for i, s in enumerate(segments) if isinstance(s, dict) and s.get("cue") == cue]
    if not found:
        raise ProposalTargetError(f"{rel} has no cue {cue!r}")
    if len(found) > 1:
        raise ProposalTargetError(f"{rel} lists cue {cue!r} {len(found)} times; the target is ambiguous")
    if not isinstance(segments[found[0]].get("text"), str):
        raise CourseContentError(rel, f"cue {cue!r} has no text string")
    return _Target(part_id, chapter_id, cue, resolved, rel, raw, text, data, found[0])


def _edit(target: _Target, new_text: str) -> str:
    """The narration file with only the bytes of the cue's text value replaced (verified by parsing)."""
    start, end = value_span(target.text, ("segments", target.segment_index, "text"))
    edited = target.text[:start] + json.dumps(new_text, ensure_ascii=False) + target.text[end:]
    expected = copy.deepcopy(target.data)
    expected["segments"][target.segment_index]["text"] = new_text
    if json.loads(edited) != expected:
        raise CourseContentError(target.file_rel, "the edit would change more than the cue text")
    return edited


def _diagnostics(root: Path, texts: dict[Path, str]) -> list[Diagnostic]:
    """``course-kit validate`` problems, read fresh (no registry cache), with ``texts`` replacing files
    (``content/course.json``, ``lesson.json`` and narration files, keyed by their unresolved path)."""
    from course_kit.validate import _course_checks

    course_text = texts.get(root / "content" / "course.json")

    def read_course():
        return _read_course(str(root), course_text)

    def read_part(part_id: str):
        return _read_part(part_id, str(root), read_course(), texts)

    problems = _course_checks(root, read_course, read_part)
    return [Diagnostic("error", p.message, p.file, p.part_id, p.chapter_id, p.field) for p in problems]


def _where(target: _Target) -> str:
    return f"{target.file_rel}: {target.chapter_id} {target.cue}"


def _field(target: _Target) -> str:
    return f"segments.{target.segment_index}.text"


def _text_checks(target: _Target, new_text: str, proposed: list[Diagnostic]) -> list[Diagnostic]:
    """Checks of the replacement itself, and whether validation could check the edited chapter at all."""
    where, field = _where(target), _field(target)
    old_text = target.data["segments"][target.segment_index]["text"]
    messages = []
    if not new_text.strip():
        messages.append(f"{where}: the replacement text is empty")
    elif new_text == old_text:
        messages.append(f"{where}: the replacement text equals the current text")
    blockers = [
        d.message
        for d in proposed
        if d.file == f"content/{target.part_id}" or d.message.startswith("narration settings:")
    ]
    if blockers:
        messages.append(f"{where}: the edited narration cannot be validated until this is fixed: {'; '.join(blockers)}")
    return [Diagnostic("error", m, target.file_rel, target.part_id, target.chapter_id, field) for m in messages]


def _subtract(a: list[Diagnostic], b: list[Diagnostic]) -> tuple[Diagnostic, ...]:
    """Diagnostics of ``a`` not in ``b``, counting repeats, in ``a``'s order."""
    left = Counter(b)
    out = []
    for d in a:
        if left[d]:
            left[d] -= 1
        else:
            out.append(d)
    return tuple(out)


# --------------------------------------------------------------------------- impacts


def _impact(before: ArtifactStatus, after: ArtifactStatus, ch: ChapterSpec, cue: str, quality: str) -> ArtifactImpact:
    part, chapter = ch.part_id, ch.id
    render = _render_command(part, chapter, quality)
    kind, changes = before.kind, (before.status, before.evidence) != (after.status, after.evidence)
    basis, detail, action = BASIS_TEXT, "unchanged by this edit", ""
    if kind == "script":
        if changes:
            detail = "the script generated from the proposed narration differs from this file"
            action = f"course-kit scripts --part {part}"
    elif kind == "timing":
        if changes or after.status == "stale":
            detail = (
                "the rendered cue text no longer matches the narration; the new cue times are known only "
                "after a re-render (with the new cue audio)"
            )
            action = render
        if after.status == "missing":
            detail = "not rendered yet; unchanged by this edit"
    elif kind == "captions":
        basis = BASIS_TIMING
        if changes or after.status == "stale":
            detail = "built from the stale timing file; the new captions depend on the re-rendered timing"
            action = render
    elif kind == "video":
        basis = BASIS_RENDER
        if changes or after.status == "stale":
            detail = "packaged with the stale timing file; a current video exists only after a re-render"
            action = render
    elif kind == "audio" and after.cue == cue:
        generate = f"course-kit narrate generate --part {part} --chapter {chapter} --cue {cue}"
        if before.status == "recording":
            basis = BASIS_AUDIO
            detail = "an instructor recording of the old text; whether it matches the new text cannot be checked"
            action = f"re-record {after.path.name}, or {generate} --overwrite-recordings"
        elif after.status == "stale":
            detail = "the new spoken text has a new audio key; the new duration is known only after synthesis"
            action = generate
        elif after.status == "missing":
            detail = "no audio yet; unchanged by this edit (the silent edition reads the new text)"
        elif after.status == "invalid":
            detail = after.detail
    return ArtifactImpact(
        kind,
        after.path,
        before.status,
        before.evidence,
        after.status,
        after.evidence,
        basis,
        detail,
        action,
        after.cue,
    )


def _impacts(root: Path, course: CourseSpec, target: _Target, edited: str) -> tuple[tuple[ArtifactImpact, ...], str]:
    try:
        current = _read_part(target.part_id, str(root), course).chapter(target.chapter_id)
        texts = {_registry_path(root, target.part_id, target.chapter_id): edited}
        proposed = _read_part(target.part_id, str(root), course, texts).chapter(target.chapter_id)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return (), f"content/{target.part_id} cannot be loaded ({type(exc).__name__}: {exc})"
    settings, lexicon, problem = artifacts.narration_inputs(root)
    before = artifacts.chapter_artifacts(current, settings, lexicon, problem)
    after = artifacts.chapter_artifacts(proposed, settings, lexicon, problem)
    pairs = zip(before.items, after.items, strict=True)
    return tuple(_impact(b, a, proposed, target.cue, before.quality) for b, a in pairs), ""


def _render_command(part: str, chapter: str, quality: str) -> str:
    """``course-kit render`` renders and packages; it defaults to draft, so keep the recorded quality."""
    flag = f" --quality {quality}" if quality in ("draft", "final") else ""
    return f"course-kit render --part {part} --chapter {chapter}{flag}"


# The engine's order: scripts are independent; a scene refuses to render a cue whose audio is stale
# (NarratedScene.cue), so audio is regenerated before the render, which also re-packages the video
# and rebuilds the captions from the new timing.
_FOLLOW_UP_ORDER = ("course-kit scripts ", "course-kit narrate generate ", "course-kit render ")


def _follow_up(impacts: tuple[ArtifactImpact, ...]) -> tuple[str, ...]:
    commands = dict.fromkeys(i.action for i in impacts if i.action and i.changes)
    return tuple(sorted(commands, key=lambda c: next(n for n, s in enumerate(_FOLLOW_UP_ORDER) if c.startswith(s))))


def _notes(course: CourseSpec, target: _Target, impacts: tuple[ArtifactImpact, ...]) -> tuple[str, ...]:
    notes = []
    if any(i.kind == "audio" and i.cue == target.cue and i.before == "recording" for i in impacts):
        notes.append(
            f"cue {target.cue} has an instructor recording of the old text: re-record it (or synthesize it "
            "with course-kit narrate generate ... --overwrite-recordings) before re-rendering; the render "
            "would otherwise use the old recording"
        )
    preview = course.narration_preview if isinstance(course.narration_preview, dict) else {}
    cues = preview.get("cues", [])
    if preview.get("part") == target.part_id and f"{target.chapter_id}/{target.cue}" in cues:
        notes.append(
            "this cue is one of the course.json narration_preview cues (course-kit narrate preview); "
            "listen to it again after synthesis"
        )
    return tuple(notes)


# --------------------------------------------------------------------------- preview and apply


def _digest(root: Path, target: _Target, new_text: object, after_sha256: str) -> str:
    payload = {
        "operation": "replace_cue_text",
        "root": str(root),
        "file": target.file_rel,
        "base_sha256": _sha256(target.raw),
        "after_sha256": after_sha256,
        "part_id": target.part_id,
        "chapter_id": target.chapter_id,
        "cue": target.cue,
        "before_text": target.data["segments"][target.segment_index]["text"],
        "after_text": new_text,
    }
    return _sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False, default=repr).encode("utf-8"))


def _not_a_string(root: Path, target: _Target, text: object, current: list[Diagnostic]) -> CueTextProposal:
    """An invalid proposal for a replacement that is not a string: no edit, no impacts."""
    message = f"{_where(target)}: the replacement text must be a string (found {type(text).__name__})"
    base = _sha256(target.raw)
    return CueTextProposal(
        root=root,
        file=target.file,
        file_rel=target.file_rel,
        part_id=target.part_id,
        chapter_id=target.chapter_id,
        cue=target.cue,
        segment_index=target.segment_index,
        before_text=target.data["segments"][target.segment_index]["text"],
        after_text=text,
        base_sha256=base,
        after_sha256=base,
        after_content=target.raw,
        diff="",
        introduced=(Diagnostic("error", message, target.file_rel, target.part_id, target.chapter_id, _field(target)),),
        resolved=(),
        preexisting=tuple(current),
        impacts=(),
        impacts_error="not computed: the replacement text is not a string",
        notes=(),
        follow_up=(),
        digest=_digest(root, target, text, base),
    )


def _build(root: Path, chapter_id: str, cue: str, text: object) -> CueTextProposal:
    course = read_course(root)
    target = _resolve_target(root, course, chapter_id, cue)
    current = _diagnostics(root, {})
    if not isinstance(text, str):
        return _not_a_string(root, target, text, current)
    edited = _edit(target, text)
    after_content = edited.encode("utf-8")
    after_sha256 = _sha256(after_content)
    proposed = _diagnostics(root, {_registry_path(root, target.part_id, target.chapter_id): edited})
    impacts, impacts_error = _impacts(root, course, target, edited)
    part, chapter = target.part_id, target.chapter_id
    diff = "".join(
        difflib.unified_diff(
            target.text.splitlines(keepends=True),
            edited.splitlines(keepends=True),
            f"a/{target.file_rel}",
            f"b/{target.file_rel}",
        )
    )
    return CueTextProposal(
        root=root,
        file=target.file,
        file_rel=target.file_rel,
        part_id=part,
        chapter_id=chapter,
        cue=cue,
        segment_index=target.segment_index,
        before_text=target.data["segments"][target.segment_index]["text"],
        after_text=text,
        base_sha256=_sha256(target.raw),
        after_sha256=after_sha256,
        after_content=after_content,
        diff=diff,
        introduced=(*_text_checks(target, text, proposed), *_subtract(proposed, current)),
        resolved=_subtract(current, proposed),
        preexisting=tuple(d for d in proposed if d in current),
        impacts=impacts,
        impacts_error=impacts_error,
        notes=_notes(course, target, impacts),
        follow_up=_follow_up(impacts),
        digest=_digest(root, target, text, after_sha256),
    )


def _registry_path(root: Path, part_id: str, chapter_id: str) -> Path:
    """The narration path as the registry builds it (unresolved): the key of the in-memory overlay."""
    return root / "content" / part_id / "narration" / f"{chapter_id}.json"


def preview_cue_text(root: Root, chapter_id: str, cue: str, text: object) -> CueTextProposal:
    """Propose replacing the text of ``cue`` in chapter ``chapter_id``; nothing is written.

    Raises :class:`ProposalTargetError` when the chapter or cue does not name exactly one segment in
    a narration file inside the course, and ``TypeError`` for a missing root or non-string ids.
    A replacement that is not a string, or an edit that fails validation, still returns a proposal,
    with ``valid`` false and the problems in ``introduced`` (a non-string has no diff and no impacts).
    ``follow_up`` lists the commands to run afterwards in the engine's order (scripts, audio, then
    render at the recorded quality); they are never run here.
    """
    return _build(course_root(root), chapter_id, cue, text)


def _write_atomically(file: Path, content: bytes, base_sha256: str) -> None:
    """Replace ``file`` by ``content`` through a temporary file in the same folder, after a last check
    that the file still has ``base_sha256``. Nothing is left behind when this raises."""
    fd, tmp_name = tempfile.mkstemp(dir=file.parent, prefix=f".{file.name}.", suffix=".tmp")
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        try:
            os.chmod(tmp, file.stat().st_mode)
        except OSError:
            pass  # the default permissions of a new file are acceptable
        if _sha256(file.read_bytes()) != base_sha256:
            raise StaleProposalError(f"{file.name} changed while the proposal was being applied")
        try:
            os.replace(tmp, file)
        except OSError as exc:
            raise ProposalWriteError(exc.errno, f"could not replace {file}: {exc}") from exc
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def apply_proposal(root: Root, proposal: CueTextProposal | FieldProposal, *, approve: str) -> AppliedProposal:
    """Write an approved proposal. ``approve`` must be ``proposal.digest``.

    Before writing, everything is recomputed from fresh reads; :class:`ProposalRejected` (nothing
    written) when the root differs, :class:`StaleProposalError` when the target file changed or the
    target no longer resolves, :class:`ProposalRejected` when the approval does not match the file
    change recomputed now, or the edit is invalid (empty, unchanged or introducing problems).
    :class:`ProposalWriteError` when the replacement itself fails (nothing written).

    Once the file is replaced this never raises: the result says ``written=True``, whether the file
    re-reads as approved (``verified``) and the chapter's artifact status. The registry caches are
    cleared so later loads see the new text.
    """
    if isinstance(proposal, FieldProposal):
        from course_kit.authoring.fields import apply_field_proposal

        return apply_field_proposal(root, proposal, approve=approve)
    if not isinstance(proposal, CueTextProposal):
        raise TypeError("apply_proposal needs a proposal from preview_cue_text or preview_field_edit")
    root = course_root(root)
    if root != proposal.root:
        raise ProposalRejected(f"the proposal is for {proposal.root}, not {root}")
    try:
        fresh = _build(root, proposal.chapter_id, proposal.cue, proposal.after_text)
    except (ProposalTargetError, CourseContentError) as exc:
        raise StaleProposalError(f"the target no longer applies: {exc}") from exc
    if fresh.file != proposal.file or fresh.base_sha256 != proposal.base_sha256:
        raise StaleProposalError(
            f"{fresh.file_rel} changed since the preview; preview again and approve the new digest"
        )
    if not (approve == proposal.digest == fresh.digest) or fresh.after_sha256 != proposal.after_sha256:
        raise ProposalRejected(
            "the approval does not match this exact file change; approve the digest of a new preview"
        )
    if not fresh.valid:
        raise ProposalRejected("the edit is not valid: " + "; ".join(d.message for d in fresh.introduced))

    previous = fresh.file.read_bytes()
    if _sha256(previous) != fresh.base_sha256:
        raise StaleProposalError(
            f"{fresh.file_rel} changed since the preview; preview again and approve the new digest"
        )
    _write_atomically(fresh.file, fresh.after_content, fresh.base_sha256)

    problems: list[str] = []
    new_sha256 = ""
    try:
        cache_clear()
        written = fresh.file.read_bytes()
        new_sha256 = _sha256(written)
        if new_sha256 != fresh.after_sha256:
            problems.append(f"{fresh.file_rel} does not have the approved content after the write")
        elif json.loads(written.decode("utf-8"))["segments"][fresh.segment_index].get("text") != fresh.after_text:
            problems.append(f"{fresh.file_rel} does not hold the approved cue text after the write")
    except Exception as exc:  # the write happened: report, never raise
        problems.append(f"verification failed ({type(exc).__name__}: {exc})")
    chapter_status, artifacts_error = None, ""
    try:
        chapter_status = _chapter_status(root, fresh.part_id, fresh.chapter_id)
    except Exception as exc:
        artifacts_error = f"{type(exc).__name__}: {exc}"
    return AppliedProposal(
        proposal=proposal,
        file=fresh.file,
        written=True,
        verified=not problems,
        problems=tuple(problems),
        previous_sha256=fresh.base_sha256,
        new_sha256=new_sha256,
        previous_content=previous,
        impacts=fresh.impacts,
        impacts_changed=fresh.impacts != proposal.impacts,
        artifacts=chapter_status,
        artifacts_error=artifacts_error,
    )


def _chapter_status(root: Path, part_id: str, chapter_id: str):
    """The edited chapter's artifact status (chapter-level: other parts are not loaded)."""
    chapter = _read_part(part_id, str(root), _read_course(str(root))).chapter(chapter_id)
    settings, lexicon, problem = artifacts.narration_inputs(root)
    return artifacts.chapter_artifacts(chapter, settings, lexicon, problem)
