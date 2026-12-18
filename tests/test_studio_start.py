"""Guided first lesson, including offline use and the boundary with the real factory."""

import subprocess
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from course_kit.studio import start
from course_kit.studio.launch import EDIT_ENV


def app():
    return AppTest.from_string("from course_kit.studio.start import home\nhome()", default_timeout=15).run()


def test_exercise(monkeypatch):
    monkeypatch.delenv(EDIT_ENV, raising=False)
    at = app()
    assert not at.exception and not at.get("download_button")
    at.button[0].click().run()
    assert not at.exception and at.get("download_button")
    assert at.text_input[0].value == start.EXAMPLE["title"]
    at.radio[0].set_value("Course with Copilot").run()
    assert not at.get("file_uploader")
    at.radio[0].set_value("Offline exercise").run()
    assert at.get("download_button")
    html = start.worksheet({**start.EXAMPLE, "notes": "<script>bad()</script>", "private": "secret"})
    assert "&lt;script&gt;" in html and "<script>" not in html and "secret" not in html


def test_review_and_approval(monkeypatch):
    calls = []
    monkeypatch.setenv(EDIT_ENV, "1")
    monkeypatch.setattr(start, "missing_tools", lambda: ["copilot"])
    monkeypatch.setattr(start, "launch", lambda plan: calls.append(plan) or (_ for _ in ()).throw(OSError("test")))
    at = app()
    at.radio[0].set_value("Course with Copilot").run()
    at.checkbox[-1].check().run()
    assert at.error and not calls
    at.button[0].click().run()
    next(field for field in at.text_input if field.label == "Who is this for?").input("Engineers").run()
    assert not at.exception and at.button[-1].disabled and not calls
    monkeypatch.setattr(start, "missing_tools", lambda: [])
    at.run()
    assert not calls
    at.button[-1].click().run()
    assert len(calls) == 1 and "Engineers" in calls[0]["brief"] and at.error


def test_isolated_creation(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.delenv(EDIT_ENV, raising=False)
    with pytest.raises(PermissionError):
        start.launch({})
    assert not list(tmp_path.iterdir())
    commands = []
    monkeypatch.setattr(subprocess, "Popen", lambda cmd, **kw: commands.append(cmd))
    monkeypatch.setenv(EDIT_ENV, "1")
    plan = dict(title="A lesson", brief="Teach", files=[("txt", b"hello")], media=False, lang="en", strategy="pwer")
    job, _ = start.launch(plan)
    assert (job / "materials/source-1.txt").read_bytes() == b"hello"
    assert (job / "materials/brief.md").read_text() == "Teach"
    assert "--no-media" in commands[0] and "--no-open" in commands[0]
    other, _ = start.launch(dict(plan, media=True, model="sample-model"))
    assert "--model=sample-model" in commands[1]
    assert other != job and "--no-media" not in commands[1]
