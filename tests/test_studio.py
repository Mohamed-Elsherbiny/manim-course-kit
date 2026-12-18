"""Course Studio (AppTest on fixture copies): read-only browsing, validated edits, builds and AI proposals."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest
from test_authoring import _course, _media, _tree

from course_kit import cli
from course_kit.factory.agent import ScriptedAgent
from course_kit.orchestration import _proc, assistant, jobs, list_jobs, worker
from course_kit.orchestration import commands as commands_module
from course_kit.studio import learner
from course_kit.studio.launch import APP, COURSES_ENV, EDIT_ENV, studio_command, studio_environment


def _studio(monkeypatch, *roots: Path, edit: bool = False) -> AppTest:
    monkeypatch.setenv(COURSES_ENV, os.pathsep.join(str(r) for r in roots))
    monkeypatch.setenv(EDIT_ENV, "1" if edit else "")
    monkeypatch.delenv("COURSE_ROOT", raising=False)
    at = AppTest.from_file(str(APP), default_timeout=60)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def _enable_editing(at: AppTest) -> AppTest:
    at.sidebar.toggle[0].set_value(True).run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def _click(at: AppTest, key: str) -> AppTest:
    at.button(key=key).click().run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def _text(at: AppTest) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption] + [s.value for s in at.subheader]
    parts += [e.value for e in at.error] + [s.value for s in at.success] + [i.value for i in at.info]
    return "\n".join(str(p) for p in parts)


def test_studio_opens_courses_read_only_and_writes_nothing(tmp_path, monkeypatch):
    root = _course(tmp_path)
    _media(root)
    other = _course(tmp_path, "other")
    tree, other_tree = _tree(root), _tree(other)

    at = _studio(monkeypatch, root, other)

    assert at.sidebar.radio(key="studio_chapter").options[0].startswith("🟡 demo · D01 First Chapter")
    assert [t.label for t in at.tabs] == [
        "Content", "Narration", "Video", "Activity", "Instructor", "Source", "Validation",
        "Assistant", "Build", "Jobs", "Publish",
    ]  # fmt: skip
    assert at.subheader[0].value == "D01 · First Chapter"
    text = _text(at)
    assert "See the first chapter." in text and any("class FirstChapter" in c.value for c in at.code)
    assert "present (presence)" in text and "Read-only" in text
    assert not [b for b in at.button if b.key.startswith(("fe_", "cue_", "learner_"))]  # no write controls
    assert at.button(key="as_prepare").disabled

    at.sidebar.radio(key="studio_chapter").set_value("D02").run()
    assert at.subheader[0].value == "D02 · Second Chapter" and "No video yet" in _text(at)
    at.sidebar.selectbox(key="studio_course").set_value(str(other)).run()
    assert not at.exception and at.subheader[0].value == "D02 · Second Chapter"  # the same chapter id stays selected
    assert _tree(root) == tree and _tree(other) == other_tree


def test_folders_are_opened_only_when_they_are_courses(tmp_path, monkeypatch):
    root = _course(tmp_path)
    monkeypatch.setenv(COURSES_ENV, "")
    monkeypatch.setenv(EDIT_ENV, "")
    at = AppTest.from_file(str(APP), default_timeout=60)
    at.run()
    assert "Open a course folder" in _text(at)
    at.sidebar.text_input(key="studio_open").input(str(tmp_path)).run()
    _click(at, "studio_open_btn")
    assert "is not a course folder" in _text(at)
    at.sidebar.text_input(key="studio_open").input(str(root)).run()
    _click(at, "studio_open_btn")
    assert at.subheader[0].value == "D01 · First Chapter"


def test_a_broken_part_is_reported_and_the_rest_stays_usable(tmp_path, monkeypatch):
    root = _course(tmp_path)
    course = root / "content" / "course.json"
    data = json.loads(course.read_text(encoding="utf-8"))
    data["parts"]["ghost"] = "A part without files"
    course.write_text(json.dumps(data), encoding="utf-8")
    at = _studio(monkeypatch, root)
    assert any("ghost" in e.value for e in at.sidebar.error)
    assert at.subheader[0].value == "D01 · First Chapter"
    assert "blocked            ghost: the part cannot be loaded" in _text(at)


def test_field_and_cue_edits_are_previewed_then_applied_by_digest(tmp_path, monkeypatch):
    root = _course(tmp_path)
    at = _enable_editing(_studio(monkeypatch, root, edit=True))
    at.text_input(key="fe_chapter__D01_title").input("A Clearer First Chapter").run()
    _click(at, "fe_chapter__D01_title_preview")
    assert "Proposed change** to `content/demo/lesson.json`" in _text(at)
    assert '+      "title": "A Clearer First Chapter",' in at.code[0].value
    _click(at, "proposal_apply")
    lesson = json.loads((root / "content" / "demo" / "lesson.json").read_text(encoding="utf-8"))
    assert lesson["chapters"][0]["title"] == "A Clearer First Chapter"
    assert "Applied to content/demo/lesson.json (verified)" in _text(at)
    assert at.subheader[0].value == "D01 · A Clearer First Chapter"

    narration = root / "content" / "demo" / "narration" / "D01.json"
    before = narration.read_bytes()
    at.text_area(key="cue_D01_c01").input("Use $x$ here.").run()
    _click(at, "cue_D01_c01_preview")
    assert at.button(key="proposal_apply").disabled and at.error
    _click(at, "proposal_discard")
    assert narration.read_bytes() == before


def test_build_panel_plans_and_runs_an_approved_job(tmp_path, monkeypatch):
    root = _course(tmp_path)
    for script in (root / "content" / "demo" / "narration").glob("*_script.md"):
        script.unlink()
    monkeypatch.setattr(jobs, "default_launcher", lambda folder: worker.run_job(folder))
    monkeypatch.setattr(commands_module, "command_for", lambda r, t, a: (
        [sys.executable, "-m", "course_kit.cli", "scripts", "--part", "demo"] if t == "write_scripts"
        else [sys.executable, "-c", "pass"], r, {**commands_module.environment(r)}))  # fmt: skip
    at = _enable_editing(_studio(monkeypatch, root, edit=True))
    at.radio(key="b_scope").set_value("part").run()
    assert "write_scripts" in _text(at)
    _click(at, "b_prepare")
    assert "write_content" in _text(at) and "Approve" in at.button(key="b_plan_start").label
    _click(at, "b_plan_start")
    job = list_jobs(root)[0]
    assert job.title == "media update (part)" and job.steps[0].status == "succeeded"
    assert len(list((root / "content" / "demo" / "narration").glob("*_script.md"))) == 2
    assert "started" in _text(at) or job.job_id in _text(at)


def test_assistant_prepares_a_revision_and_the_author_applies_it(tmp_path, monkeypatch):
    root = _course(tmp_path)
    identity = ["-c", "user.name=t", "-c", "user.email=t@localhost"]
    (root / ".copier-answers.yml").write_text("package_name: demo_pkg\n", encoding="utf-8")
    (root / ".gitignore").write_text("build/\n", encoding="utf-8")
    for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "fixture"]):
        subprocess.run(["git", *identity, *args], cwd=root, check=True, capture_output=True)
    monkeypatch.setenv("COURSE_KIT_WORKTREES", str(tmp_path / "worktrees"))

    def script(step_id, prompt, course):
        lesson = course / "content" / "demo" / "lesson.json"
        lesson.write_text(lesson.read_text(encoding="utf-8").replace("See the first chapter.", "See it."), "utf-8")
        return "shortened the objective"

    seen = []
    monkeypatch.setattr(
        assistant, "AGENT_FACTORY", lambda arguments: seen.append(dict(arguments)) or ScriptedAgent(script)
    )
    monkeypatch.setattr(assistant, "GATE_FACTORY", lambda: lambda course: [])
    monkeypatch.setattr(jobs, "default_launcher", lambda folder: worker.run_job(folder))
    at = _enable_editing(_studio(monkeypatch, root, edit=True))
    at.text_area(key="as_request").input("Shorter objective.").run()
    model_key = next(w.key for w in at.text_input if w.key.startswith("as_model_"))
    at.text_input(key=model_key).input("gpt-test").run()
    _click(at, "as_prepare")
    assert "send_to_agent" in _text(at)
    assert at.session_state["as_plan"].steps[0].arguments["model"] == "gpt-test"
    _click(at, "as_plan_start")
    job = list_jobs(root)[0]
    assert job.status == "succeeded" and seen[-1]["model"] == "gpt-test"
    from course_kit.studio.views import _finished_message

    kind, message = _finished_message(str(root), job.job_id)
    assert kind == "success" and "1 file(s) changed; ready to apply" in message and "Assistant tab" in message
    at.run()
    assert "Result of the last request" in _text(at) and "1 file(s) changed; ready to apply" in _text(at)
    assert "Change set** (1 file(s))" in _text(at)
    assert f"jobs_rv_apply_{job.job_id}" in [b.key for b in at.button]  # also reviewable in the Jobs tab
    _click(at, f"as_rv_apply_{job.job_id}")
    assert "See it." in (root / "content" / "demo" / "lesson.json").read_text(encoding="utf-8")
    assert assistant.review_decision(root, job.job_id) == "applied"
    assert "Result of the last request" in _text(at)  # stays visible, now marked applied
    assert "Change set** (1 file(s)) · applied" in _text(at)


def test_learner_app_starts_only_on_request_and_stops(tmp_path):
    root = _course(tmp_path)
    assert learner.status(root) is None and learner.app_file(root) == "app.py"
    assert learner.command(root, 8999)[:4] == [sys.executable, "-m", "streamlit", "run"]

    def launch(argv, cwd):
        return subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], **_proc.group_flags()).pid

    info = learner.start(root, launcher=launch)
    assert learner.status(root)["pid"] == info["pid"] and info["url"].startswith("http://localhost:")
    learner.stop(root)
    assert learner.status(root) is None and not _proc.alive(info["pid"])


def test_studio_command_line(tmp_path, monkeypatch, capsys):
    root = _course(tmp_path)
    argv = studio_command(8601, True)
    assert argv[1:4] == ["-m", "streamlit", "run"] and argv[4].endswith("app.py") and "8601" in argv
    assert argv[argv.index("--server.address") + 1] == "localhost"
    env = studio_environment([root], edit=True)
    assert env[COURSES_ENV] == str(root) and env[EDIT_ENV] == "1" and "COURSE_ROOT" not in env
    assert cli.main(["studio", "--course", str(tmp_path / "nope")]) == 2
    assert "not a course folder" in capsys.readouterr().out
    args = cli.build_parser().parse_args(["studio", "--course", str(root), "--edit", "--port", "8700"])
    assert args.func.__name__ == "cmd_studio" and args.edit and args.port == 8700


@pytest.fixture(autouse=True)
def _clear_studio_cache():
    import streamlit as st

    st.cache_data.clear()
    yield


def test_content_tab_follows_the_part_strategy(tmp_path, monkeypatch):
    from strategy_examples import use_strategy

    root = _course(tmp_path)
    use_strategy(root, "worked_examples")
    lesson = root / "content" / "demo" / "lesson.json"
    data = json.loads(lesson.read_text(encoding="utf-8"))
    del data["chapters"][0]["practice"]
    lesson.write_text(json.dumps(data, indent=2), encoding="utf-8")
    at = _enable_editing(_studio(monkeypatch, root, edit=True))
    text = _text(at)
    assert "worked_examples — Worked examples, then independent practice" in text
    assert "watch → study → practice → apply" in text and "needs practice in this chapter" in at.warning[0].value
    labels = [e.label for e in at.expander]
    assert "Worked example" in labels and "Practice — missing" in labels
    assert at.selectbox(key="fe_part_demo__strategy").options[0].startswith("pwer")
    assert "Convert this part to a strategy" in at.selectbox(key="as_op").options


def test_publish_wizard(tmp_path, monkeypatch):
    from course_kit import deploy_cli

    root = _course(tmp_path)
    other = _course(tmp_path, "second")
    (root / "streamlit_app.py").write_text("# guest")
    (root / "uv.lock").touch()
    monkeypatch.setattr(deploy_cli, "_requirements", lambda root: deploy_cli.HEADER + "streamlit==1.51\n")
    at = _studio(monkeypatch, root, other, edit=True)
    at.radio(key=f"publish_{root}").set_value("Guest course").run()
    assert not any(b.key == "publish_preview" for b in at.button)
    _enable_editing(at)
    _click(at, "publish_preview")
    assert not (root / "cloud").exists()
    apply = next(b.key for b in at.button if b.key.startswith("publish_apply_"))
    monkeypatch.setattr(deploy_cli, "_requirements", lambda root: deploy_cli.HEADER + "streamlit==1.52\n")
    _click(at, apply)
    assert not (root / "cloud").exists()
    _click(at, "publish_preview")
    _click(at, next(b.key for b in at.button if b.key.startswith("publish_apply_")))
    assert (root / "cloud/streamlit_app.py").read_text() == deploy_cli.ENTRY
    at.radio(key=f"publish_{root}").set_value("Classroom").run()
    at.text_input(key=f"url_{root}").set_value("https://course.streamlit.app").run()
    _click(at, "publish_preview")
    assert any("course.streamlit.app/oauth2callback" in c.value for c in at.code)
    at.sidebar.selectbox(key="studio_course").set_value(str(other)).run()
    assert at.radio(key=f"publish_{other}").value == "Personal"
    assert not (other / "cloud").exists()


def test_guided_workspace(tmp_path, monkeypatch):
    root = _course(tmp_path)
    before = _tree(root)
    at = _studio(monkeypatch, root)
    at.sidebar.toggle(key="studio_guided").set_value(True).run()
    assert not at.exception and "See the first chapter." in _text(at)
    for task in ["Narration", "Activity", "Ask AI", "Build", "Preview", "Jobs", "Share"]:
        at.radio(key="guided_task").set_value(task).run()
        assert not at.exception, task
    at.sidebar.toggle(key="studio_guided").set_value(False).run()
    assert not at.exception and at.tabs[0].label == "Content"
    assert _tree(root) == before


def test_studio_home_and_return(tmp_path, monkeypatch):
    root = _course(tmp_path)
    before = _tree(root)
    at = _studio(monkeypatch, root, edit=True)
    _click(at, "studio_new")
    assert at.title[0].value == "Create a lesson"
    _click(at, "studio_new")
    assert at.subheader[0].value == "D01 · First Chapter"
    assert not at.sidebar.toggle[0].value
    assert _tree(root) == before
