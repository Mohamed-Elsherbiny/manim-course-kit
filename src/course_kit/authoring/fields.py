"""Validated change proposals for course, part and chapter fields (ADR 0003, field operations).

:func:`preview_field_edit` edits one field of ``content/course.json`` or a part's ``lesson.json``
in memory: only the bytes of that value change (an absent optional field is appended to its object
with the surrounding layout), the whole course is validated as it is and with the edit, and the
generated files whose status changes are listed. :func:`apply_field_proposal` (reached through
:func:`course_kit.authoring.apply_proposal`) writes it when given the proposal's ``digest``.
"""

from __future__ import annotations

import copy
import difflib
import json
from dataclasses import dataclass
from pathlib import Path

from course_kit import content_schema as schema
from course_kit.authoring import artifacts
from course_kit.authoring._jsonspan import format_like, insert_member, value_span
from course_kit.authoring.model import (
    BASIS_TEXT,
    AppliedProposal,
    ArtifactImpact,
    CourseContentError,
    Diagnostic,
    FieldProposal,
    FieldTarget,
    ProposalRejected,
    ProposalTargetError,
    StaleProposalError,
)
from course_kit.authoring.project import STRATEGY_FIELDS, Root, course_root, read_course
from course_kit.authoring.proposals import (
    _chapter_part,
    _diagnostics,
    _sha256,
    _subtract,
    _write_atomically,
)
from course_kit.registry import CourseSpec, _read_course, _read_part, cache_clear

# The fields Studio and the course agent may edit, per level (types from content_schema).
EDITABLE: dict[str, tuple[str, ...]] = {
    "course": ("title", "page_title", "attribution"),
    "part": ("title", "learning_outcomes", "teaching_sequence", "strategy", "driving_problem", "project"),
    "chapter": (
        "title",
        "objective",
        "prediction",
        "reflection",
        "sources",
        "prerequisites",
        "experiments",
        *STRATEGY_FIELDS,
    ),
}
# String fields that may be empty.
_MAY_BE_EMPTY = {("course", "attribution")}
_AGAIN = "preview again and approve the new digest"


def field_kind(level: str, name: str) -> str:
    return next(f.kind for f in schema.fields(level) if f.name == name)


@dataclass(frozen=True)
class _FieldFile:
    target: FieldTarget
    part_id: str
    chapter_id: str
    file: Path  # resolved
    key: Path  # unresolved path, as the registry builds it (the overlay key)
    file_rel: str
    raw: bytes
    text: str
    data: dict
    json_path: tuple  # path of the object holding the field

    @property
    def obj(self) -> dict:
        node = self.data
        for step in self.json_path:
            node = node[step]
        return node


def _check_target(target: object) -> FieldTarget:
    if not isinstance(target, FieldTarget):
        raise TypeError("target must be a FieldTarget")
    for name in ("level", "field", "part_id", "chapter_id"):
        if not isinstance(getattr(target, name), str):
            raise TypeError(f"FieldTarget.{name} must be a string")
    if target.level not in EDITABLE:
        raise ProposalTargetError(f"unknown level {target.level!r} (editable: {', '.join(EDITABLE)})")
    if target.field not in EDITABLE[target.level]:
        allowed = ", ".join(EDITABLE[target.level])
        raise ProposalTargetError(f"{target.level} field {target.field!r} is not editable (editable: {allowed})")
    return target


def _resolve(root: Path, course: CourseSpec, target: FieldTarget) -> _FieldFile:
    part_id, chapter_id, path = "", "", ()
    if target.level == "course":
        key = root / "content" / "course.json"
    else:
        if target.level == "part":
            part_id = target.part_id
            if part_id not in course.parts:
                raise ProposalTargetError(f"no part {part_id!r} in {root} (parts: {', '.join(course.parts)})")
        else:
            chapter_id = target.chapter_id
            part_id = _chapter_part(root, course, chapter_id)
        key = root / "content" / part_id / "lesson.json"
    file = key.resolve()
    if not file.is_relative_to(root):
        raise ProposalTargetError(f"{key.relative_to(root).as_posix()} resolves outside the course ({file})")
    if not file.is_file():
        raise ProposalTargetError(f"no file {key.relative_to(root).as_posix()}")
    rel = file.relative_to(root).as_posix()
    raw = file.read_bytes()
    try:
        text = raw.decode("utf-8")
        data = json.loads(text)
    except ValueError as exc:
        raise CourseContentError(rel, f"cannot be read as UTF-8 JSON ({exc})") from exc
    if not isinstance(data, dict):
        raise CourseContentError(rel, "must be a JSON object")
    if target.level == "chapter":
        chapters = data.get("chapters")
        index = [i for i, ch in enumerate(chapters) if isinstance(ch, dict) and ch.get("id") == chapter_id]
        path = ("chapters", index[0])
    return _FieldFile(target, part_id, chapter_id, file, key, rel, raw, text, data, path)


def _edit(ff: _FieldFile, value: object) -> str:
    """The file with only the field's value replaced (or the field appended), verified by parsing."""
    name = ff.target.field
    if name in ff.obj:
        start, end = value_span(ff.text, (*ff.json_path, name))
        edited = ff.text[:start] + format_like(value, ff.text, start, end) + ff.text[end:]
    else:
        edited = insert_member(ff.text, ff.json_path, name, json.dumps(value, ensure_ascii=False))
    expected = copy.deepcopy(ff.data)
    node = expected
    for step in ff.json_path:
        node = node[step]
    node[name] = value
    if json.loads(edited) != expected:
        raise CourseContentError(ff.file_rel, f"the edit would change more than {name!r}")
    return edited


def _where(ff: _FieldFile) -> str:
    t = ff.target
    owner = {"course": "course", "part": f"part {ff.part_id}", "chapter": f"chapter {ff.chapter_id}"}[t.level]
    return f"{ff.file_rel}: {owner} {t.field}"


def _field_path(ff: _FieldFile) -> str:
    return ".".join(str(s) for s in (*ff.json_path, ff.target.field))


def _value_checks(ff: _FieldFile, value: object, proposed: list[Diagnostic] | None) -> list[Diagnostic]:
    t, where = ff.target, _where(ff)
    kind = field_kind(t.level, t.field)
    messages = []
    if not schema.check_type(value, kind):
        messages.append(f"{where}: the value must be {kind} (found {type(value).__name__})")
    elif t.field in ff.obj and ff.obj[t.field] == value:
        messages.append(f"{where}: the value equals the current value")
    elif kind == "str" and not value.strip() and (t.level, t.field) not in _MAY_BE_EMPTY:
        messages.append(f"{where}: the value is empty")
    if proposed is not None and ff.part_id:
        blockers = [d.message for d in proposed if d.file == f"content/{ff.part_id}"]
        if blockers:
            messages.append(f"{where}: the edited part cannot be validated until this is fixed: {'; '.join(blockers)}")
    return [Diagnostic("error", m, ff.file_rel, ff.part_id, ff.chapter_id, _field_path(ff)) for m in messages]


def _scope(course: CourseSpec, ff: _FieldFile) -> list[str]:
    return list(course.parts) if ff.target.level == "course" else [ff.part_id]


def _impacts(root: Path, ff: _FieldFile, edited: str) -> tuple[tuple[ArtifactImpact, ...], str]:
    """Generated files whose status changes: recomputed with and without the edit (scripts are the
    only generated files built from these fields)."""
    overlay = {ff.key: edited}
    try:
        course = _read_course(str(root))
        proposed_course = _read_course(str(root), overlay.get(root / "content" / "course.json"))
        impacts = []
        for part_id in _scope(course, ff):
            now = _read_part(part_id, str(root), course)
            after = _read_part(part_id, str(root), proposed_course, overlay)
            for ch_now, ch_after in zip(now.chapters, after.chapters, strict=True):
                if ff.chapter_id and ch_now.id != ff.chapter_id:
                    continue
                b, a = artifacts.script_status(ch_now), artifacts.script_status(ch_after)
                if (b.status, b.evidence) != (a.status, a.evidence):
                    detail = "the script generated from the proposed content differs from this file"
                    action = f"course-kit scripts --part {part_id}"
                    impacts.append(
                        ArtifactImpact(
                            "script", a.path, b.status, b.evidence, a.status, a.evidence, BASIS_TEXT, detail, action
                        )
                    )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return (), f"cannot be computed ({type(exc).__name__}: {exc})"
    return tuple(impacts), ""


def _digest(root: Path, ff: _FieldFile, value: object, after_sha256: str) -> str:
    t = ff.target
    payload = {
        "operation": "edit_field",
        "root": str(root),
        "file": ff.file_rel,
        "base_sha256": _sha256(ff.raw),
        "after_sha256": after_sha256,
        "level": t.level,
        "field": t.field,
        "part_id": ff.part_id,
        "chapter_id": ff.chapter_id,
        "before_present": t.field in ff.obj,
        "before_value": ff.obj.get(t.field),
        "after_value": value,
    }
    return _sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False, default=repr).encode("utf-8"))


def _proposal(root, ff, value, **kw) -> FieldProposal:
    return FieldProposal(
        root=root,
        file=ff.file,
        file_rel=ff.file_rel,
        target=ff.target,
        part_id=ff.part_id,
        chapter_id=ff.chapter_id,
        json_path=(*ff.json_path, ff.target.field),
        before_present=ff.target.field in ff.obj,
        before_value=copy.deepcopy(ff.obj.get(ff.target.field)),
        after_value=value,
        base_sha256=_sha256(ff.raw),
        **kw,
    )


def _build(root: Path, target: FieldTarget, value: object) -> FieldProposal:
    target = _check_target(target)
    course = read_course(root)
    ff = _resolve(root, course, target)
    current = _diagnostics(root, {})
    bad_kind = not schema.check_type(value, field_kind(target.level, target.field))
    if bad_kind:
        base = _sha256(ff.raw)
        return _proposal(
            root, ff, value,
            after_sha256=base, after_content=ff.raw, diff="", introduced=tuple(_value_checks(ff, value, None)),
            resolved=(), preexisting=tuple(current), impacts=(), impacts_error="not computed: the value has the "
            "wrong kind", notes=(), follow_up=(), digest=_digest(root, ff, value, base),
        )  # fmt: skip
    value = copy.deepcopy(value)
    edited = _edit(ff, value)
    after_content = edited.encode("utf-8")
    after_sha256 = _sha256(after_content)
    proposed = _diagnostics(root, {ff.key: edited})
    impacts, impacts_error = _impacts(root, ff, edited)
    diff = "".join(
        difflib.unified_diff(
            ff.text.splitlines(keepends=True), edited.splitlines(keepends=True), f"a/{ff.file_rel}", f"b/{ff.file_rel}"
        )
    )
    notes = () if impacts or impacts_error else ("no generated file depends on this field",)
    return _proposal(
        root,
        ff,
        value,
        after_sha256=after_sha256,
        after_content=after_content,
        diff=diff,
        introduced=(*_value_checks(ff, value, proposed), *_subtract(proposed, current)),
        resolved=_subtract(current, proposed),
        preexisting=tuple(d for d in proposed if d in current),
        impacts=impacts,
        impacts_error=impacts_error,
        notes=notes,
        follow_up=tuple(dict.fromkeys(i.action for i in impacts if i.action)),
        digest=_digest(root, ff, value, after_sha256),
    )


def preview_field_edit(root: Root, target: FieldTarget, value: object) -> FieldProposal:
    """Propose setting ``target`` to ``value``; nothing is written.

    :class:`ProposalTargetError` when the level or field is not editable, the part is unknown, or
    the chapter id does not name exactly one chapter inside the course; ``TypeError`` for a missing
    root or a target that is not a :class:`FieldTarget`. A value of the wrong kind, an unchanged or
    empty value, or an edit that introduces validation problems returns an invalid proposal.
    """
    return _build(course_root(root), target, value)


def apply_field_proposal(root: Root, proposal: FieldProposal, *, approve: str) -> AppliedProposal:
    """Write an approved field proposal (same rules as :func:`course_kit.authoring.apply_proposal`)."""
    root = course_root(root)
    if root != proposal.root:
        raise ProposalRejected(f"the proposal is for {proposal.root}, not {root}")
    try:
        fresh = _build(root, proposal.target, proposal.after_value)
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
        node = json.loads(written.decode("utf-8"))
        for step in fresh.json_path:
            node = node[step]
        if new_sha256 != fresh.after_sha256:
            problems.append(f"{fresh.file_rel} does not have the approved content after the write")
        elif node != fresh.after_value:
            problems.append(f"{fresh.file_rel} does not hold the approved value after the write")
    except Exception as exc:  # the write happened: report, never raise
        problems.append(f"verification failed ({type(exc).__name__}: {exc})")
    chapter_status, artifacts_error = None, ""
    if fresh.chapter_id:
        try:
            chapter = _read_part(fresh.part_id, str(root), _read_course(str(root))).chapter(fresh.chapter_id)
            settings, lexicon, problem = artifacts.narration_inputs(root)
            chapter_status = artifacts.chapter_artifacts(chapter, settings, lexicon, problem)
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
