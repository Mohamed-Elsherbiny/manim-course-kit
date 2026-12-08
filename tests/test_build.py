"""Incremental builds: atomic writes, render inputs, artifact freshness and build plans (fixture copies)."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from test_authoring import _chapter, _course, _edit, _media, _tree

from course_kit import _atomic, cli, registry
from course_kit.authoring import INFERRED, VERIFIED, get_build_status, list_artifacts, plan_build
from course_kit.narration import tts
from course_kit.orchestration import plan_tools
from course_kit.scripts_md import chapter_script, write_scripts
from course_kit.video.inputs import changed_inputs, render_inputs


@pytest.mark.parametrize("newline", ["\n", "\r\n", None])
def test_atomic_writes_produce_the_bytes_of_write_text_and_keep_the_old_file_on_failure(tmp_path, monkeypatch, newline):
    text = "line one\nligne deux · é\n"
    plain, atomic = tmp_path / "plain.txt", tmp_path / "atomic.txt"
    plain.write_text(text, encoding="utf-8", newline=newline)
    _atomic.write_text_atomic(atomic, text, newline=newline)
    assert atomic.read_bytes() == plain.read_bytes()

    def fail(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr(_atomic.os, "replace", fail)
    with pytest.raises(OSError):
        _atomic.write_text_atomic(atomic, "new content", newline=newline)
    assert atomic.read_bytes() == plain.read_bytes() and sorted(p.name for p in tmp_path.iterdir()) == [
        "atomic.txt",
        "plain.txt",
    ]


def test_engine_writers_keep_their_exact_output(tmp_path, monkeypatch):
    root = _course(tmp_path)
    monkeypatch.setenv("COURSE_ROOT", str(root))
    registry.cache_clear()
    paths = write_scripts("demo")
    for path, chapter_id in zip(paths, ("D01", "D02"), strict=True):
        assert path.read_bytes() == chapter_script(_chapter(root, chapter_id)).encode("utf-8")
    _media(root)  # synthesizes c01 through generate_segments and save_manifest
    manifest_file = tts.manifest_path(root / "assets" / "audio" / "demo")
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    assert manifest_file.read_bytes() == (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    assert not list(root.rglob("*.tmp"))
    registry.cache_clear()


def test_render_inputs_record_course_files_only_and_report_changes(tmp_path):
    root = _course(tmp_path)
    core = root / "src" / "demo_pkg" / "core.py"
    core.parent.mkdir(parents=True)
    core.write_text("A = 1\n", encoding="utf-8")
    data = root / "data" / "demo" / "run.csv"
    data.parent.mkdir(parents=True)
    data.write_text("t,y\n0,1\n", encoding="utf-8")
    (root / ".venv" / "lib").mkdir(parents=True)
    (root / ".venv" / "lib" / "dep.py").write_text("", encoding="utf-8")
    modules = [root / "animations" / "demo.py", core, root / ".venv" / "lib" / "dep.py", os.__file__, ""]

    inputs = render_inputs(root, modules, ["data/demo/run.csv", tmp_path / "elsewhere.csv"])

    assert inputs["format"] == 1 and inputs["engine"]
    assert list(inputs["files"]) == ["animations/demo.py", "data/demo/run.csv", "src/demo_pkg/core.py"]
    assert changed_inputs(root, inputs) == [] and changed_inputs(root, None) is None
    core.write_text("A = 2\n", encoding="utf-8")
    data.unlink()
    assert changed_inputs(root, inputs) == ["data/demo/run.csv (removed)", "src/demo_pkg/core.py"]


def _record_inputs(root: Path) -> None:
    """D01's timing as if rendered with this engine: the scene module is a recorded input."""
    timing = root / "assets" / "captions" / "demo" / "D01_timing.json"
    _edit(timing, lambda t: t.update(inputs=render_inputs(root, [root / "animations" / "demo.py"])))


def test_recorded_inputs_make_videos_current_or_stale(tmp_path):
    root = _course(tmp_path)
    _media(root)
    d01 = list_artifacts(root).chapter("D01")
    assert (d01.video.status, d01.video.evidence) == ("present", "presence")  # rendered before inputs existed

    _record_inputs(root)
    d01 = list_artifacts(root).chapter("D01")
    assert (d01.timing.status, d01.video.status, d01.video.evidence) == ("current", "current", INFERRED)

    (root / "app.py").write_text("# the learner app changed\n", encoding="utf-8")  # not a render input
    assert list_artifacts(root).chapter("D01").video.status == "current"

    scenes = root / "animations" / "demo.py"
    scenes.write_text(scenes.read_text(encoding="utf-8") + "# moved a label\n", encoding="utf-8")
    d01 = list_artifacts(root).chapter("D01")
    assert (d01.timing.status, d01.timing.evidence) == ("stale", VERIFIED)
    assert "render inputs changed since the render: animations/demo.py" in d01.timing.detail
    assert (d01.video.status, d01.video.evidence) == ("stale", INFERRED)
    assert (d01.captions.status, d01.script.status) == ("stale", "current")


def _actions(plan) -> list[tuple]:
    return [
        (a.tool, a.chapter_id or a.part_id, a.arguments.get("cues"), a.arguments.get("quality")) for a in plan.actions
    ]


def test_a_no_change_build_reuses_everything_and_lists_unverified_videos(tmp_path):
    root = _course(tmp_path)
    _media(root)
    plan = plan_build(root)
    # D02 was never synthesized or rendered; the part uses synthesis (c01 of D01 is in the manifest).
    assert _actions(plan) == [("narration_generate", "D02", None, None), ("render_chapters", "D02", None, "draft")]
    assert plan.unverified == ("demo/D01",) and plan.blocked == ()
    d01 = next(c for c in plan.chapters if c.chapter_id == "D01")
    assert d01.actions == () and "content/demo/narration/D01_script.md" in d01.reusable
    assert "assets/audio/demo/D01_c02.wav" in d01.reusable
    assert _actions(plan_build(root, include_unverified=True))[1] == ("render_chapters", "D01", None, "draft")
    assert _actions(plan_build(root, chapters=["D01"], quality="final", include_unverified=True)) == [
        ("render_chapters", "D01", None, "final")
    ]
    _record_inputs(root)
    plan = plan_build(root, chapters=["D01"])
    assert plan.up_to_date and plan.unverified == ()
    status = get_build_status(root)
    assert status.counts["video"] == {"current": 1, "missing": 1} and status.actions == 2
    tree = _tree(root)
    plan_build(root)
    assert _tree(root) == tree  # planning writes nothing


def test_targeted_changes_invalidate_only_their_dependents(tmp_path):
    root = _course(tmp_path)
    _media(root)
    _record_inputs(root)
    narration = root / "content" / "demo" / "narration" / "D01.json"
    _edit(narration, lambda n: n["segments"][0].update(text="A changed first cue."))

    plan = plan_build(root, chapters=["D01"])

    assert _actions(plan) == [
        ("write_scripts", "demo", None, None),
        ("narration_generate", "D01", ["c01"], None),
        ("render_chapters", "D01", None, "draft"),
    ]
    reasons = plan.actions[2].reasons
    assert "narration text changed" in reasons[0] and reasons[-1] == "cue audio is regenerated"
    d01 = plan.chapters[0]
    assert "assets/audio/demo/D01_c02.wav" in d01.reusable  # the other cue keeps its audio

    # The instructor-recorded cue's text changes: the chapter is blocked until it is re-recorded.
    _edit(narration, lambda n: n["segments"][1].update(text="A changed second cue."))
    plan = plan_build(root, chapters=["D01"])
    assert [a.tool for a in plan.actions] == ["write_scripts", "narration_generate"]
    assert plan.blocked and "re-record c02" in plan.blocked[0]


def test_stale_captions_are_repackaged_when_the_render_is_still_in_build(tmp_path):
    root = _course(tmp_path)
    _media(root)
    _record_inputs(root)
    d01 = _chapter(root, "D01")
    d01.caption_path.write_text("WEBVTT\n\nhand-edited\n", encoding="utf-8")
    assert _actions(plan_build(root, chapters=["D01"]))[0][0] == "render_chapters"  # no render output in build/

    timing = json.loads(d01.timing_path.read_text(encoding="utf-8"))
    (root / "build" / "timings" / "480p15").mkdir(parents=True)
    (root / "build" / "timings" / "480p15" / "D01.json").write_text(json.dumps(timing), encoding="utf-8")
    video = root / "build" / "media" / "videos" / "demo" / "480p15" / "FirstChapter.mp4"
    video.parent.mkdir(parents=True)
    video.write_bytes(b"\x00")
    plan = plan_build(root, chapters=["D01"])
    assert _actions(plan) == [("package_videos", "D01", None, "draft")] and plan.actions[0].reasons == (
        "captions stale",
    )


def test_build_plans_become_execution_plans_and_the_media_command(tmp_path, monkeypatch, capsys):
    root = _course(tmp_path)
    _media(root)
    build = plan_build(root)
    plan = plan_tools(root, build.to_calls(), title="media update")
    assert [s.step_id for s in plan.steps] == ["01-narration_generate-demo-D02", "02-render_chapters-demo-D02"]
    assert {"synthesize", "replace_media", "run_course_code"} <= set(plan.approvals)

    monkeypatch.setenv("COURSE_ROOT", str(root))
    assert cli.main(["media", "plan"]) == 1
    out = capsys.readouterr().out
    assert "narration_generate demo/D02" in out and "unverified         demo/D01" in out
    assert cli.main(["media", "plan", "--json", "--chapter", "D01"]) == 0
    assert json.loads(capsys.readouterr().out)["unverified"] == ["demo/D01"]
    assert cli.main(["media", "update"]) == 3
    lines = capsys.readouterr().out.splitlines()
    assert any(line.startswith("digest: ") for line in lines) and lines[-1].startswith("to run it:")
