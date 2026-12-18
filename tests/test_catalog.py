import json
import shutil
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from types import SimpleNamespace

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from course_kit.classroom.service import Classroom, Database, Identity
from course_kit.registry import course_context, load_course, load_part, project_root
from course_kit.ui.catalog import Course, run_catalog


@pytest.fixture
def pair(course_root, tmp_path):
    other = tmp_path / "second"
    shutil.copytree(course_root, other)
    path = other / "content/course.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data.update(course_id="second", title="Second course")
    path.write_text(json.dumps(data))
    return course_root, other


def test_parallel_catalog_roots(pair):
    barrier = Barrier(2)

    def visit(root):
        with course_context(root):
            barrier.wait(timeout=5)
            chapter = load_part("demo").chapter("D01")
            assert chapter.video_path.is_relative_to(root)
            assert chapter.caption_path.is_relative_to(root)
            assert chapter.timing_path.is_relative_to(root)
            return load_course().course_id

    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(visit, pair)) == ["demo", "second"]
    with pytest.raises(RuntimeError), course_context(pair[1]):
        raise RuntimeError
    assert project_root() == pair[0]
    with pytest.raises(ValueError, match="distinct"):
        run_catalog([Course(pair[0], print)] * 2)


def _app(pair, access="enrolled"):
    script = f"""
import streamlit as st
from course_kit.ui.catalog import Course, run_catalog
from course_kit.registry import load_course
def lab(activity):
    st.text(load_course().course_id + " " + activity)
run_catalog([Course({str(pair[0])!r}, lab, {access!r}), Course({str(pair[1])!r}, lab)])
"""
    app = AppTest.from_string(script, default_timeout=20).run()
    assert not app.exception
    return app


def test_guest_catalog(pair, monkeypatch):
    monkeypatch.setattr(st, "secrets", {})
    app = _app(pair, "guest")
    assert [b.key for b in app.button] == ["catalog_open_demo"]
    app.button[0].click().run()
    assert app.title[0].value == "Demo Part"
    app.button(key="catalog_home").click().run()
    assert app.title[0].value == "Course catalog"
    assert not _app(pair, "signed_in").button


def test_switch_enrollment_work_and_feedback(pair, tmp_path, monkeypatch):
    db = Database(tmp_path / "shared.sqlite")
    db.migrate()
    student = Identity("issuer", "s")
    reviewer = Identity("issuer", "r")
    for course in ("demo", "second"):
        room = Classroom(db, course, frozenset({reviewer}))
        room.submit(student, "same", "item", "v", course + " answer")
        room.add_feedback(reviewer, student, "same", "OK", course + " comment")
    config = {
        "database_url": str(db.location),
        "reviewers": {"demo": [vars(student)]},
        "courses": {"second": {"students": [dict(vars(student), cohort="lab")]}},
    }
    monkeypatch.setattr(st, "secrets", {"classroom": config, "auth": {}})
    monkeypatch.setattr(st, "user", SimpleNamespace(to_dict=lambda: dict(iss="issuer", sub="s", is_logged_in=True)))
    app = _app(pair)
    app.button(key="catalog_open_demo").click().run()
    assert any(c.label == "Instructor review" for c in app.checkbox)
    app.checkbox(key="mine_demo").check().run()
    assert [c.value for c in app.code] == ["demo answer"]
    assert "demo comment" in app.text[0].value
    app.checkbox(key="mine_demo").uncheck().run()
    app.sidebar.radio(key="nav_page_demo").set_value("D02").run()
    assert "demo DA02" in [t.value for t in app.text]
    app.session_state["draft"] = "private"
    app.button(key="catalog_home").click().run()
    app.button(key="catalog_open_second").click().run()
    assert not app.exception
    assert "draft" not in app.session_state and app.title[0].value == "Demo Part"
    assert not any(c.label == "Instructor review" for c in app.checkbox)
    app.sidebar.radio(key="nav_page_demo").set_value("D02").run()
    assert "second DA02" in [t.value for t in app.text]
    app.checkbox(key="mine_second").check().run()
    assert [c.value for c in app.code] == ["second answer"]
    assert "second comment" in app.text[0].value
    config["courses"].clear()
    app.run()
    assert not app.exception and app.title[0].value == "Course catalog"
    assert not app.code and not any(b.key == "catalog_open_second" for b in app.button)


def test_manifest_launch(pair, tmp_path, monkeypatch):
    from course_kit.ui.catalog import load_catalog

    monkeypatch.setattr(st, "secrets", {})
    monkeypatch.syspath_prepend(str(tmp_path))
    (tmp_path / "catalog_test_labs.py").write_text("def render_lab(activity): pass")
    manifest = tmp_path / "catalog.toml"
    manifest.write_text("""
title = "Engineering"
[[courses]]
root = "course"
labs = "catalog_test_labs"
access = "guest"
[[courses]]
root = "second"
labs = "catalog_test_labs"
""")
    app = AppTest.from_string(f"from course_kit.ui.catalog import run_manifest\nrun_manifest({str(manifest)!r})").run()
    assert not app.exception
    assert app.title[0].value == "Engineering"
    assert [b.key for b in app.button] == ["catalog_open_demo"]
    manifest.write_text('[[courses]]\nroot = "../other"\nlabs = "catalog_test_labs"')
    with pytest.raises(ValueError, match="within"):
        load_catalog(manifest)


def test_email_session_survives_switch(pair, monkeypatch):
    from course_kit.classroom.email_codes import EmailCodes

    config = {"database_url": "unused", "email_codes": {"project": "a" * 20, "publishable_key": "sb_publishable_test"}}
    monkeypatch.setattr(st, "secrets", {"classroom": config})
    provider = EmailCodes("a" * 20, "sb_publishable_test")
    monkeypatch.setattr(
        EmailCodes, "request", lambda *a, **kw: dict(id="id", email="test@example.org", email_confirmed_at="now")
    )
    app = _app(pair, "signed_in")
    app.session_state["_email_session"] = (provider.issuer, "temporary")
    app.run()
    app.button(key="catalog_open_demo").click().run()
    app.button(key="catalog_home").click().run()
    assert app.session_state["_email_session"] == (provider.issuer, "temporary")
    app.button(key="catalog_open_demo").click().run()
    monkeypatch.setattr(EmailCodes, "request", lambda *a, **kw: {})
    app.run()
    assert not app.exception and app.title[0].value == "Course catalog"
    assert "_email_session" not in app.session_state
