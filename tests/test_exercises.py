"""Coding exercises on the fixture course: contract, CPython check, notebooks, scripts, CLI and the app step."""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path

import pytest
from strategy_examples import EXERCISE, add_exercises
from streamlit.testing.v1 import AppTest

from course_kit import exercises
from course_kit.cli import main
from course_kit.registry import load_part
from course_kit.scripts_md import chapter_script
from course_kit.ui.i18n import TEXTS
from course_kit.validate import validate_course

APP = str(Path(__file__).resolve().parent / "fixture_course" / "app.py")


@pytest.fixture
def course(course_root) -> Path:
    (course_root / "animations").mkdir()
    (course_root / "animations" / "demo.py").write_text(
        "class FirstChapter(NarratedScene):\n    pass\n\n\nclass SecondChapter(NarratedScene):\n    pass\n",
        encoding="utf-8",
    )
    add_exercises(course_root)
    return course_root


def test_exercises_validate_and_malformed_ones_are_reported(course):
    assert validate_course(course) == []
    bad = [
        {**EXERCISE, "starter": "def mean(values)\n    return 0\n"},
        {**EXERCISE, "tests": "assert True\n", "data": ["data/demo/missing.txt"]},
        {**EXERCISE, "data": ["sources/x.txt"], "extra": 1},
    ]
    add_exercises(course, exercises=bad)
    problems = "\n".join(validate_course(course))
    assert "exercise 1: 'starter' is not valid Python (line 1: expected ':')" in problems
    assert "exercise 2: 'tests' must define at least one top-level function test_...()" in problems
    assert "exercise 3: id 'mean' is used twice in this chapter" in problems
    assert "exercise 3: unknown key(s) extra" in problems
    assert "data 'data/demo/missing.txt' is not a file" in problems
    assert "data 'sources/x.txt' must name a file or folder inside data/" in problems


def test_check_runs_solution_and_starter_with_the_data_files(course):
    (result,) = exercises.check(course, load_part("demo").chapters[0])
    assert result.ok and result.solution.score == 2 and result.solution.output == "2.0\n"
    assert result.starter.score == 0 and "mean([1, 2, 3]) should be 2" in result.starter.results[0].message
    broken = {**EXERCISE, "solution": "def mean(values):\n    return values[10]\n"}
    run = exercises.run(course, broken, broken["solution"])
    assert not run.passed and run.results[0].message == "IndexError: list index out of range"
    crash = exercises.run(course, broken, "x = 1 / 0\n")
    assert crash.error.startswith('  File "<your code>", line 1') and "ZeroDivisionError" in crash.error


def test_cli_checks_exercises_and_writes_notebooks_that_run(course, tmp_path, capsys):
    assert main(["exercises", "check"]) == 0
    assert main(["exercises", "notebooks", "--out", str(tmp_path / "nb"), "--solutions"]) == 0
    out = capsys.readouterr().out
    assert "ok   D01 mean" in out and "1 exercise(s), 0 problem(s)" in out
    notebook = json.loads((tmp_path / "nb" / "demo" / "D01_solutions.ipynb").read_text(encoding="utf-8"))
    code = ["".join(c["source"]) for c in notebook["cells"] if c["cell_type"] == "code"]
    assert len(code) == 3 and "samples.txt" in code[0]  # the data file is embedded
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    here, printed = os.getcwd(), io.StringIO()
    os.chdir(run_dir)
    try:
        namespace: dict = {}
        with contextlib.redirect_stdout(printed):
            for cell in code:
                exec(cell, namespace)
    finally:
        os.chdir(here)
    assert "✔ test_file" in printed.getvalue() and "2 / 2 checks passed" in printed.getvalue()
    add_exercises(course, exercises=[{**EXERCISE, "starter": EXERCISE["solution"]}])
    assert main(["exercises", "check"]) == 1
    assert "the starter code already passes every test" in capsys.readouterr().out


def test_script_lists_exercises_only_when_set(course):
    with_code, without = load_part("demo").chapters
    assert "## Coding exercises" in chapter_script(with_code) and "def mean(values):" in chapter_script(with_code)
    assert "Coding exercises" not in chapter_script(without)


def test_code_step_keeps_results_in_the_session(course):
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    at.sidebar.radio(key="nav_page_demo").set_value("D01").run()
    assert not at.exception, at.exception
    titles = [str(s.value) for s in at.subheader if " · " in str(s.value)]
    assert [t.split(" · ", 1)[1].split(" — ")[0] for t in titles] == [
        "Predict",
        "Watch",
        "Explore",
        "Code it",
        "Reflect",
    ]
    texts = TEXTS["en"]
    assert texts["code_solution_locked"] in [c.value for c in at.caption]
    assert "step_D01_code_notebook" in [b.key for b in at.get("download_button")]
    at.session_state["step_D01_code_mean_attempts"] = 1
    at.session_state["step_D01_code_mean_passed"] = True
    at.run()
    assert texts["code_status_passed"] in [s.value for s in at.success]
    assert texts["code_solution"] in [e.label for e in at.expander]
    at.sidebar.radio(key="nav_page_demo").set_value("D02").run()
    assert not any(" · Code it" in str(s.value) for s in at.subheader)


def test_code_events_update_the_session_once(course, monkeypatch):
    from course_kit.ui import app, steps

    session: dict = {}
    monkeypatch.setattr(steps, "ss", session)
    monkeypatch.setattr(app, "ss", session)
    ch = load_part("demo").chapters[0]
    steps.record_code_event(ch, EXERCISE, {"event": "1", "action": "run", "code": "x = 1"})
    assert session["step_D01_code_mean_code"] == "x = 1" and "step_D01_code_mean_attempts" not in session
    event = {"event": "2", "action": "check", "code": "y", "score": 1, "total": 2, "passed": False}
    steps.record_code_event(ch, EXERCISE, event)
    steps.record_code_event(ch, EXERCISE, {**event, "event": "3", "score": 2, "passed": True})
    assert session["step_D01_code_mean_attempts"] == 2 and session["step_D01_code_mean_passed"]
    assert "- Coding exercises: 1 / 1 solved" in app.progress_markdown(load_part("demo"))


def test_optional_classroom_hooks(course):
    script = """
import streamlit as st
from course_kit.ui.app import run
from course_kit.ui.extensions import AppHooks

def account(course):
    if st.sidebar.checkbox("View submissions", key="mine"):
        st.title("My submissions")
        return True
    return False

def editor(course, ch, ex, **kwargs):
    assert kwargs["starter"] == ex["starter"]
    return {"event": "snapshot", "action": "submit", "code": "edited after check"}

def feedback(course, ch, ex):
    st.caption(st.session_state[f"step_{ch.id}_code_{ex['id']}_code"])

hooks = AppHooks(account_page=account, editor=editor, after_exercise=feedback,
                 after_chapter=lambda part, ch: st.caption("Reflection " + ch.id))
run(st.write, hooks=hooks)
"""
    at = AppTest.from_string(script, default_timeout=30).run()
    at.sidebar.radio(key="nav_page_demo").set_value("D01").run()
    assert not at.exception, at.exception
    captions = [item.value for item in at.caption]
    assert captions.index("edited after check") < captions.index("Reflection D01")
    at.sidebar.checkbox(key="mine").check().run()
    assert not at.exception
    assert at.title[0].value == "My submissions"
    assert "Reflection D01" not in [item.value for item in at.caption]


def test_extension_scope_restored_after_exception(monkeypatch):
    from course_kit.ui import app
    from course_kit.ui.extensions import AppHooks, _hooks, _lab

    previous = _hooks.get(), _lab.get()

    def fail(active):
        assert active is _hooks.get()
        assert _lab.get() is print
        raise RuntimeError("interrupted")

    monkeypatch.setattr(app, "_render_app", fail)
    with pytest.raises(RuntimeError, match="interrupted"):
        app.run(print, hooks=AppHooks())
    assert (_hooks.get(), _lab.get()) == previous
