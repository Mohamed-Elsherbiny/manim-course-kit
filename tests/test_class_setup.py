from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from course_kit.lesson_builder import create
from course_kit.studio import class_setup as setup
from course_kit.studio.start import EXAMPLE


def lesson(tmp_path):
    return create(dict(EXAMPLE, alternative="14 m", cues=[dict(text="Look.", pause=0.5)]), tmp_path)


def test_upgrade(tmp_path, monkeypatch):
    root = lesson(tmp_path)
    old = (root / "content/course.json").read_bytes()
    plan = setup.proposal(root)

    def lock(*args, cwd, **kwargs):
        (cwd / "uv.lock").write_text("locked")

    monkeypatch.setattr(setup.subprocess, "run", lock)
    setup.apply(root, plan)
    assert not setup.proposal(root)
    assert old == (root / "content/course.json").read_bytes()
    assert "classroom_hooks" in (root / "streamlit_app.py").read_text()
    with pytest.raises(ValueError):
        setup.apply(root, plan)


def test_rehearsal(tmp_path, monkeypatch):
    root = lesson(tmp_path)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    app = AppTest.from_string(
        f"from pathlib import Path\nfrom course_kit.studio.class_setup import practice\npractice(Path({str(root)!r}))"
    ).run()
    app.text_area[0].input("11 m").run()
    app.button[0].click().run()
    app.radio[0].set_value("Student B").run()
    assert not app.text
    app.radio[0].set_value("Teacher").run()
    app.text_input[0].input("Well done").run()
    app.button[0].click().run()
    app.radio[0].set_value("Student A").run()
    assert not app.exception and "Well done" in app.text[-1].value


def test_lock_failure(tmp_path, monkeypatch):
    root = lesson(tmp_path)
    plan = setup.proposal(root)

    def fail(*a, **kw):
        raise OSError()

    monkeypatch.setattr(setup.subprocess, "run", fail)
    with pytest.raises(ValueError, match="lock dependencies"):
        setup.apply(root, plan)
    assert setup.proposal(root) == plan
