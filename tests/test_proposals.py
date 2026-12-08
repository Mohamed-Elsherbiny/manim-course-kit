"""Validated change proposals (course_kit.authoring.preview_cue_text / apply_proposal) on fixture copies."""

from __future__ import annotations

import dataclasses
import json
import os
import shlex
import shutil
from pathlib import Path

import pytest
from test_authoring import FIXTURE, _course, _edit, _media, _tree

from course_kit import cli, registry
from course_kit.authoring import (
    BASIS_AUDIO,
    BASIS_RENDER,
    BASIS_TEXT,
    BASIS_TIMING,
    INFERRED,
    PRESENCE,
    VERIFIED,
    CourseContentError,
    ProposalRejected,
    ProposalTargetError,
    ProposalWriteError,
    StaleProposalError,
    apply_proposal,
    list_artifacts,
    preview_cue_text,
)
from course_kit.authoring import proposals as proposals_module
from course_kit.validate import validate_course

NEW = "The output follows the input, scaled by a gain."


def _narration(root: Path, chapter_id: str = "D01") -> Path:
    return root / "content" / "demo" / "narration" / f"{chapter_id}.json"


def _impacts(proposal) -> dict[tuple[str, str], tuple]:
    return {
        (i.kind, i.cue): (i.before, i.before_evidence, i.after, i.after_evidence, i.basis) for i in proposal.impacts
    }


def _caches():
    return registry._load_course.cache_info(), registry._load_part.cache_info()


def test_preview_reports_diff_validation_and_impacts_and_changes_nothing(tmp_path):
    root = _course(tmp_path)
    _media(root)  # D01: scripts, timing and captions current, video present, c01 synthesized, c02 recorded
    registry.cache_clear()
    cached = registry.load_part("demo", root)
    caches, tree = _caches(), _tree(root)

    proposal = preview_cue_text(root, "D01", "c01", NEW)

    assert _tree(root) == tree and _caches() == caches and registry.load_part("demo", root) is cached
    assert proposal.valid and (proposal.introduced, proposal.resolved, proposal.preexisting) == ((), (), ())
    assert (proposal.file, proposal.file_rel, proposal.part_id, proposal.segment_index) == (
        _narration(root),
        "content/demo/narration/D01.json",
        "demo",
        0,
    )
    assert proposal.before_text == "Welcome to the first fixture chapter." and proposal.after_text == NEW
    changed = [line for line in proposal.diff.splitlines() if line[:1] in "+-" and line[:3] not in ("+++", "---")]
    assert [line[0] for line in changed] == ["-", "+"] and NEW in changed[1]
    assert _impacts(proposal) == {
        ("script", ""): ("current", VERIFIED, "stale", VERIFIED, BASIS_TEXT),
        ("timing", ""): ("current", VERIFIED, "stale", VERIFIED, BASIS_TEXT),
        ("captions", ""): ("current", VERIFIED, "stale", INFERRED, BASIS_TIMING),
        ("video", ""): ("present", PRESENCE, "stale", INFERRED, BASIS_RENDER),
        ("audio", "c01"): ("current", VERIFIED, "stale", VERIFIED, BASIS_TEXT),
        ("audio", "c02"): ("recording", PRESENCE, "recording", PRESENCE, BASIS_TEXT),
    }
    assert [i.established for i in proposal.impacts] == [True, True, False, False, True, True]
    assert proposal.follow_up == (
        "course-kit scripts --part demo",
        "course-kit narrate generate --part demo --chapter D01 --cue c01",
        "course-kit render --part demo --chapter D01 --quality draft",
    )
    assert len(proposal.notes) == 1 and "narration_preview" in proposal.notes[0]

    recording = preview_cue_text(root, "D01", "c02", NEW)
    recorded = _impacts(recording)
    assert recorded[("audio", "c02")] == ("recording", PRESENCE, "recording", PRESENCE, BASIS_AUDIO)
    assert recorded[("audio", "c01")][2] == "current"
    assert recording.follow_up == (
        "course-kit scripts --part demo",
        "course-kit render --part demo --chapter D01 --quality draft",
    )
    assert "instructor recording of the old text: re-record it" in recording.notes[0]
    assert _tree(root) == tree


def test_follow_up_commands_run_in_the_engine_order_at_the_recorded_quality(tmp_path, monkeypatch):
    root = _course(tmp_path)
    _media(root)
    _edit(root / "assets" / "captions" / "demo" / "D01_timing.json", lambda d: d.update(quality="final"))
    follow_up = preview_cue_text(root, "D01", "c01", NEW).follow_up
    assert [c.split()[1] for c in follow_up] == ["scripts", "narrate", "render"]
    assert follow_up[-1].endswith("--quality final")  # render defaults to draft: keep the final edition

    monkeypatch.setenv("COURSE_ROOT", str(root))
    registry.cache_clear()
    parser = cli.build_parser()
    handlers = [parser.parse_args(shlex.split(c)[1:]).func.__name__ for c in follow_up]
    assert handlers == ["cmd_scripts", "cmd_generate", "cmd_render"]


def test_invalid_edits_are_reported_with_the_validate_rules_and_rejected(tmp_path):
    root = _course(tmp_path)
    original = _narration(root).read_bytes()

    markup = preview_cue_text(root, "D01", "c02", "The output is y = $K u$.")
    (problem,) = markup.introduced
    assert not markup.valid and problem.field == "segments" and problem.chapter_id == "D01"
    check = tmp_path / "check"
    shutil.copytree(root, check)
    _narration(check).write_bytes(markup.after_content)
    assert problem.message in validate_course(check)

    empty = preview_cue_text(root, "D01", "c02", "   ")
    unchanged = preview_cue_text(root, "D01", "c02", markup.before_text)
    not_text = preview_cue_text(root, "D01", "c02", None)
    assert [d.message.split(": ")[-1] for d in empty.introduced] == ["the replacement text is empty"]
    assert [d.message.split(": ")[-1] for d in unchanged.introduced] == ["the replacement text equals the current text"]
    assert [d.message.split(": ")[-1] for d in not_text.introduced] == [
        "the replacement text must be a string (found NoneType)"
    ]
    assert (not_text.valid, not_text.diff, not_text.impacts, not_text.follow_up) == (False, "", (), ())
    assert not_text.after_content == original and not_text.introduced[0].field == "segments.1.text"
    assert unchanged.diff == "" and empty.introduced[0].field == "segments.1.text"
    for proposal in (markup, empty, unchanged, not_text, preview_cue_text(root, "D01", "c02", ["a list"])):
        with pytest.raises(ProposalRejected, match="not valid"):
            apply_proposal(root, proposal, approve=proposal.digest)
    assert _narration(root).read_bytes() == original


def test_preexisting_problems_do_not_block_but_an_unvalidatable_chapter_does(tmp_path):
    root = tmp_path / "course"
    shutil.copytree(FIXTURE, root)  # no animations/: two pre-existing scene problems
    _edit(root / "content" / "course.json", lambda d: d["parts"].update(broken="Broken part"))
    (root / "content" / "broken").mkdir()
    (root / "content" / "broken" / "lesson.json").write_text("{", encoding="utf-8")

    proposal = preview_cue_text(root, "D01", "c02", NEW)
    assert proposal.valid and proposal.introduced == ()
    assert {d.file for d in proposal.preexisting} == {"animations/demo.py", "content/broken"}
    with pytest.raises(CourseContentError):
        list_artifacts(root)  # the whole-course listing fails on the unrelated part ...
    applied = apply_proposal(root, proposal, approve=proposal.digest)
    assert applied.written and applied.verified and applied.artifacts.chapter_id == "D01"  # ... the chapter report not

    _narration(root, "D02").write_text("{", encoding="utf-8")  # now the edited part itself cannot load
    blocked = preview_cue_text(root, "D01", "c01", NEW)
    assert not blocked.valid and "cannot be validated until this is fixed" in blocked.introduced[0].message
    assert blocked.impacts == () and blocked.impacts_error.startswith("content/demo cannot be loaded")


def test_targets_must_name_one_segment_inside_the_course(tmp_path):
    root = _course(tmp_path)
    with pytest.raises(ProposalTargetError, match="no chapter 'D09'"):
        preview_cue_text(root, "D09", "c01", NEW)
    with pytest.raises(ProposalTargetError, match="has no cue 'c09'"):
        preview_cue_text(root, "D01", "c09", NEW)

    _edit(_narration(root, "D02"), lambda d: d["segments"].append(dict(d["segments"][0])))
    with pytest.raises(ProposalTargetError, match="lists cue 'c01' 2 times"):
        preview_cue_text(root, "D02", "c01", NEW)

    other = tmp_path / "other"
    shutil.copytree(FIXTURE, other)
    _edit(other / "content" / "course.json", lambda d: d["parts"].update(extra="Extra"))
    (other / "content" / "extra").mkdir()
    shutil.copy(other / "content" / "demo" / "lesson.json", other / "content" / "extra" / "lesson.json")
    with pytest.raises(ProposalTargetError, match=r"'D01' is used 2 times \(demo, extra\)"):
        preview_cue_text(other, "D01", "c01", NEW)

    outside = tmp_path / "outside"
    outside.mkdir()
    shutil.copy(_narration(root), outside / "X.json")
    _edit(outside / "X.json", lambda d: d.update(chapter_id="../../../../outside/X"))
    _edit(root / "content" / "demo" / "lesson.json", lambda d: d["chapters"][0].update(id="../../../../outside/X"))

    escaping = tmp_path / "escaping"
    shutil.copytree(FIXTURE, escaping)
    escape = tmp_path / "escape"  # <escaping>/content/../../escape
    shutil.copytree(FIXTURE / "content" / "demo", escape)
    _edit(escape / "lesson.json", lambda d: (d.update(part_id="../../escape"), d["chapters"][0].update(id="E01")))
    shutil.move(escape / "narration" / "D01.json", escape / "narration" / "E01.json")
    _edit(escaping / "content" / "course.json", lambda d: d["parts"].update({"../../escape": "Escape"}))

    untouched = _tree(outside) | _tree(escape)
    with pytest.raises(ProposalTargetError, match="resolves outside the course"):
        preview_cue_text(root, "../../../../outside/X", "c01", NEW)
    with pytest.raises(ProposalTargetError, match=r"not searched: \.\./\.\./escape"):
        preview_cue_text(escaping, "E01", "c01", NEW)
    assert _tree(outside) | _tree(escape) == untouched


def test_apply_rejects_stale_tampered_unapproved_and_foreign_proposals(tmp_path):
    root = _course(tmp_path)
    proposal = preview_cue_text(root, "D01", "c01", NEW)
    for approve in ("", "0" * 64):
        with pytest.raises(ProposalRejected, match="approval does not match"):
            apply_proposal(root, proposal, approve=approve)
    tampered = dataclasses.replace(proposal, after_text="Another text entirely.")
    with pytest.raises(ProposalRejected, match="approval does not match"):
        apply_proposal(root, tampered, approve=proposal.digest)
    with pytest.raises(ProposalRejected, match="approval does not match"):
        apply_proposal(root, dataclasses.replace(proposal, after_sha256="0" * 64), approve=proposal.digest)
    other = _course(tmp_path, "other")
    with pytest.raises(ProposalRejected, match="the proposal is for"):
        apply_proposal(other, proposal, approve=proposal.digest)

    _edit(_narration(root), lambda d: d["segments"][1].update(text="An intervening edit."))
    with pytest.raises(StaleProposalError, match="changed since the preview"):
        apply_proposal(root, proposal, approve=proposal.digest)
    _edit(_narration(root), lambda d: d["segments"].append(dict(d["segments"][0])))  # now c01 is ambiguous
    with pytest.raises(StaleProposalError, match="no longer applies"):
        apply_proposal(root, proposal, approve=proposal.digest)
    assert b"An intervening edit." in _narration(root).read_bytes()
    assert _narration(other).read_bytes() == (FIXTURE / "content" / "demo" / "narration" / "D01.json").read_bytes()


def test_last_minute_change_is_detected_and_nothing_is_left_behind(tmp_path, monkeypatch):
    root = _course(tmp_path)
    proposal = preview_cue_text(root, "D01", "c01", NEW)
    real_fsync = os.fsync

    def concurrent_writer(fd):
        real_fsync(fd)
        _narration(root).write_text('{"chapter_id": "D01", "segments": []}', encoding="utf-8")

    monkeypatch.setattr(proposals_module.os, "fsync", concurrent_writer)
    with pytest.raises(StaleProposalError, match="while the proposal was being applied"):
        apply_proposal(root, proposal, approve=proposal.digest)
    assert _narration(root).read_text(encoding="utf-8") == '{"chapter_id": "D01", "segments": []}'
    assert sorted(p.name for p in _narration(root).parent.iterdir()) == ["D01.json", "D02.json"]


def test_the_edit_targets_the_value_json_reads_even_with_escapes_and_duplicate_keys(tmp_path):
    root = _course(tmp_path)
    raw = (
        '{"chapter_id": "D01", "segments": [\n'
        '  {"cue": "c01", "beat": "a", "text": "ignored", "text": "Say \\"hi\\" to caf\\u00e9 [x]."},\n'
        '  {"cue": "c02", "beat": "b", "text": "Second cue."}\n'
        "]}\n"
    )
    _narration(root).write_text(raw, encoding="utf-8", newline="")
    proposal = preview_cue_text(root, "D01", "c01", NEW)
    assert proposal.before_text == 'Say "hi" to café [x].'
    assert proposal.after_content.decode("utf-8") == raw.replace('"Say \\"hi\\" to caf\\u00e9 [x]."', json.dumps(NEW))
    assert any("[x]" in d.message for d in proposal.resolved)  # the old text was unspeakable


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_apply_replaces_only_the_cue_text_and_reports_the_predicted_statuses(tmp_path, newline):
    root = _course(tmp_path)
    _media(root)
    data = json.loads(_narration(root).read_text(encoding="utf-8"))
    layout = json.dumps(data | {"future_key": {"kept": [1, 2.50]}}, indent=3).replace("\n", newline) + newline
    _narration(root).write_bytes(layout.encode("utf-8"))
    tree, original = _tree(root), _narration(root).read_bytes()
    text = "Le gain multiplie l’entrée — « simple »."
    proposal = preview_cue_text(root, "D01", "c01", text)
    registry.cache_clear()
    registry.load_part("demo", root)

    applied = apply_proposal(root, proposal, approve=proposal.digest)

    assert (applied.written, applied.verified, applied.problems, applied.impacts_changed) == (True, True, (), False)
    assert applied.previous_content == original and applied.new_sha256 == proposal.after_sha256
    new = _narration(root).read_bytes()
    old_token = json.dumps(proposal.before_text).encode("utf-8")
    assert new == original.replace(old_token, json.dumps(text, ensure_ascii=False).encode("utf-8"), 1)
    assert "l’entrée".encode() in new and new.count(newline.encode()) == original.count(newline.encode())
    assert json.loads(new)["future_key"] == {"kept": [1, 2.5]}
    after = _tree(root)
    # Only the narration file changed; its folder's modification time changes too (atomic rename).
    changed = {k for k in tree if tree[k] != after.get(k)}
    assert set(after) == set(tree)
    assert changed == {"content/demo/narration/D01.json", "content/demo/narration"}
    assert registry.load_part("demo", root).chapter("D01").narration[0].text == text
    predicted = [(i.kind, i.cue, i.after, i.after_evidence) for i in proposal.impacts]
    assert predicted == [(a.kind, a.cue, a.status, a.evidence) for a in applied.artifacts.items]
    assert predicted == [(a.kind, a.cue, a.status, a.evidence) for a in list_artifacts(root).chapter("D01").items]


def test_impacts_are_recomputed_at_apply(tmp_path):
    root = _course(tmp_path)
    _media(root)
    proposal = preview_cue_text(root, "D01", "c01", NEW)
    (root / "assets" / "audio" / "demo" / "D01_c02.wav").unlink()  # audio evidence changes, the file change does not
    applied = apply_proposal(root, proposal, approve=proposal.digest)
    assert applied.written and applied.impacts_changed
    assert {(i.kind, i.cue): i.after for i in applied.impacts}[("audio", "c02")] == "missing"


def test_write_outcome_is_explicit_before_and_after_the_replacement(tmp_path, monkeypatch):
    root = _course(tmp_path)
    original = _narration(root).read_bytes()
    proposal = preview_cue_text(root, "D01", "c01", NEW)

    def refuse(src, dst):
        raise PermissionError(13, "file in use")

    with monkeypatch.context() as m:
        m.setattr(proposals_module.os, "replace", refuse)
        with pytest.raises(ProposalWriteError) as exc:
            apply_proposal(root, proposal, approve=proposal.digest)
    assert exc.value.written is False and _narration(root).read_bytes() == original
    assert sorted(p.name for p in _narration(root).parent.iterdir()) == ["D01.json", "D02.json"]

    def broken_report(*args):
        raise RuntimeError("report failed")

    with monkeypatch.context() as m:
        m.setattr(proposals_module, "_chapter_status", broken_report)
        applied = apply_proposal(root, proposal, approve=proposal.digest)
    assert (applied.written, applied.verified, applied.artifacts) == (True, True, None)
    assert applied.artifacts_error == "RuntimeError: report failed" and _narration(root).read_bytes() != original

    second = preview_cue_text(root, "D01", "c02", NEW)
    before_second = _narration(root).read_bytes()
    with monkeypatch.context() as m:  # another program writes right after the replacement
        m.setattr(proposals_module, "cache_clear", lambda: _narration(root).write_text("{}", encoding="utf-8"))
        applied = apply_proposal(root, second, approve=second.digest)
    assert (applied.written, applied.verified) == (True, False)
    assert "does not have the approved content" in applied.problems[0] and applied.previous_content == before_second


# --------------------------------------------------------------------------- field edits (course, part, chapter)

from course_kit.authoring import FieldProposal, FieldTarget, preview_field_edit  # noqa: E402


def _lesson(root: Path) -> Path:
    return root / "content" / "demo" / "lesson.json"


def _changed_lines(diff: str) -> list[str]:
    return [line for line in diff.splitlines() if line[:1] in "+-" and line[:3] not in ("+++", "---")]


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_chapter_field_edit_changes_only_that_value_and_predicts_the_script(tmp_path, newline):
    root = _course(tmp_path)
    _media(root)
    lesson = _lesson(root)
    lesson.write_bytes(lesson.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", newline.encode()))
    before, tree = lesson.read_bytes(), _tree(root)

    proposal = preview_field_edit(root, FieldTarget("chapter", "title", chapter_id="D01"), "Première étape")

    assert _tree(root) == tree and isinstance(proposal, FieldProposal) and proposal.valid
    assert (proposal.part_id, proposal.chapter_id, proposal.json_path) == ("demo", "D01", ("chapters", 0, "title"))
    assert proposal.before_value == "First Chapter" and proposal.before_present
    assert [line[0] for line in _changed_lines(proposal.diff)] == ["-", "+"]
    assert [(i.kind, i.before, i.after) for i in proposal.impacts] == [("script", "current", "stale")]
    assert proposal.follow_up == ("course-kit scripts --part demo",)

    result = apply_proposal(root, proposal, approve=proposal.digest)
    after = lesson.read_bytes()
    assert result.written and result.verified and result.artifacts.script.status == "stale"
    assert after == before.replace(b'"First Chapter"', '"Première étape"'.encode())
    assert registry.load_part("demo", root).chapter("D01").title == "Première étape"
    assert validate_course(root) == []


def test_absent_optional_fields_are_appended_with_the_object_layout(tmp_path):
    root = _course(tmp_path)
    lesson = _lesson(root)
    before = lesson.read_text(encoding="utf-8")

    proposal = preview_field_edit(root, FieldTarget("chapter", "prerequisites", chapter_id="D02"), ["D01"])

    assert proposal.valid and not proposal.before_present and proposal.before_value is None
    assert proposal.notes == ("no generated file depends on this field",) and proposal.impacts == ()
    apply_proposal(root, proposal, approve=proposal.digest)
    text = lesson.read_text(encoding="utf-8")
    assert '"explanation": "Yes."},\n      "prerequisites": ["D01"]\n    }' in text
    assert json.loads(text)["chapters"][1]["prerequisites"] == ["D01"]
    assert text.replace(',\n      "prerequisites": ["D01"]', "") == before

    course = preview_field_edit(root, FieldTarget("course", "attribution"), "")
    assert course.valid and _changed_lines(course.diff)[1] == '+  "attribution": "",'


def test_multi_line_lists_keep_their_indentation(tmp_path):
    root = _course(tmp_path)
    lesson = _lesson(root)
    multi = '"learning_outcomes": [\n    "Recognize a fixture.",\n    "Navigate the shell."\n  ],'
    lesson.write_text(
        lesson.read_text(encoding="utf-8").replace(
            '"learning_outcomes": ["Recognize a fixture.", "Navigate the shell."],', multi
        ),
        encoding="utf-8",
    )
    outcomes = ["Recognize a fixture.", "Navigate the shell.", "Edit a field."]

    proposal = preview_field_edit(root, FieldTarget("part", "learning_outcomes", part_id="demo"), outcomes)

    assert proposal.valid and [line for line in _changed_lines(proposal.diff)] == [
        '-    "Navigate the shell."',
        '+    "Navigate the shell.",',
        '+    "Edit a field."',
    ]


@pytest.mark.parametrize(
    ("target", "value", "message"),
    [
        (FieldTarget("chapter", "title", chapter_id="D01"), 3, "the value must be str (found int)"),
        (FieldTarget("chapter", "title", chapter_id="D01"), "First Chapter", "equals the current value"),
        (FieldTarget("course", "title"), "  ", "the value is empty"),
        (FieldTarget("chapter", "prerequisites", chapter_id="D01"), ["D02"], "D02"),
        (
            FieldTarget("chapter", "reflection", chapter_id="D01"),
            {"question": "Q?", "options": ["A", "B"], "correct": 5, "explanation": "E."},
            "reflection",
        ),
    ],
)
def test_invalid_field_values_are_reported_and_rejected(tmp_path, target, value, message):
    root = _course(tmp_path)
    tree = _tree(root)

    proposal = preview_field_edit(root, target, value)

    assert not proposal.valid and any(message in d.message for d in proposal.introduced)
    with pytest.raises(ProposalRejected):
        apply_proposal(root, proposal, approve=proposal.digest)
    assert _tree(root) == tree


def test_field_targets_must_be_editable_and_unambiguous(tmp_path):
    root = _course(tmp_path)
    with pytest.raises(ProposalTargetError, match="not editable"):
        preview_field_edit(root, FieldTarget("chapter", "scene_class", chapter_id="D01"), "X")
    with pytest.raises(ProposalTargetError, match="unknown level"):
        preview_field_edit(root, FieldTarget("activity", "title"), "X")
    with pytest.raises(ProposalTargetError, match="no part 'nope'"):
        preview_field_edit(root, FieldTarget("part", "title", part_id="nope"), "X")
    with pytest.raises(ProposalTargetError, match="no chapter 'D09'"):
        preview_field_edit(root, FieldTarget("chapter", "title", chapter_id="D09"), "X")
    with pytest.raises(TypeError):
        preview_field_edit(root, ("chapter", "title"), "X")


def test_field_apply_rejects_stale_and_unapproved_proposals(tmp_path):
    root = _course(tmp_path)
    proposal = preview_field_edit(root, FieldTarget("course", "page_title"), "Demo Course Studio")
    assert proposal.valid and proposal.impacts == ()
    with pytest.raises(ProposalRejected):
        apply_proposal(root, proposal, approve="0" * 64)
    other = dataclasses.replace(proposal, after_value="Something else")
    with pytest.raises(ProposalRejected):
        apply_proposal(root, other, approve=proposal.digest)
    course_file = root / "content" / "course.json"
    course_file.write_text(course_file.read_text(encoding="utf-8").replace("Demo part", "Demo"), encoding="utf-8")
    with pytest.raises(StaleProposalError):
        apply_proposal(root, proposal, approve=proposal.digest)
    fresh = preview_field_edit(root, FieldTarget("course", "page_title"), "Demo Course Studio")
    assert apply_proposal(root, fresh, approve=fresh.digest).verified
    assert registry.load_course(root).page_title == "Demo Course Studio"


def test_strategy_switch_is_blocked_until_the_strategy_fields_exist(tmp_path):
    from strategy_examples import CHAPTER

    root = _course(tmp_path)
    switch = preview_field_edit(root, FieldTarget("part", "strategy", part_id="demo"), "poe")
    assert not switch.valid
    assert [d.field for d in switch.introduced] == ["explanation", "explanation"]

    for chapter_id in ("D01", "D02"):
        value = CHAPTER["poe"](chapter_id)["explanation"]
        added = preview_field_edit(root, FieldTarget("chapter", "explanation", chapter_id=chapter_id), value)
        assert added.valid and not added.before_present
        apply_proposal(root, added, approve=added.digest)

    switch = preview_field_edit(root, FieldTarget("part", "strategy", part_id="demo"), "poe")
    assert switch.valid and switch.introduced == ()
    apply_proposal(root, switch, approve=switch.digest)
    assert registry.load_part("demo", root).strategy == "poe" and validate_course(root) == []
    unknown = preview_field_edit(root, FieldTarget("part", "strategy", part_id="demo"), "flipped")
    assert not unknown.valid and "not supported" in unknown.introduced[0].message
