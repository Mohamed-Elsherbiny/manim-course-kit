"""Application checks with Streamlit AppTest (headless; no browser)."""

from __future__ import annotations

from pathlib import Path

import pytest
from course_kit.registry import available_parts, load_part
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")
PAGES = [(p, page) for p in available_parts() for page in ["overview", *load_part(p).chapter_ids(), "check"]]


def _app() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    return at


def _goto(at: AppTest, page: str, part: str = "part01") -> AppTest:
    if at.sidebar.selectbox(key="nav_part").value != part:
        at.sidebar.selectbox(key="nav_part").set_value(part).run()
    at.sidebar.radio(key=f"nav_page_{part}").set_value(page).run()
    assert not at.exception, at.exception
    return at


@pytest.mark.parametrize("part,page", PAGES)
def test_every_page_renders_for_learners_and_teachers(part, page):
    at = _goto(_app(), page, part)
    at.sidebar.radio(key="course_role").set_value("teacher").run()
    assert not at.exception, at.exception


def test_a01_fit_needs_the_button_and_is_invalidated_by_new_data():
    at = _goto(_app(), "S01")
    assert "a01_fit" not in at.session_state
    at.button(key="a01_fit_btn").click().run()
    model, _ = at.session_state["a01_fit"]
    assert abs(model.gain - 2.0) < 0.1 and abs(model.tau - 1.5) < 0.2
    at.button(key="a01_use").click().run()
    assert at.slider(key="a01_K").value == round(model.gain, 2)
    at.radio(key="a01_noise").set_value(0.15).run()
    assert "a01_fit" not in at.session_state
    assert any("invalidated" in str(w.value) for w in at.warning)


def test_teacher_view_is_hidden_from_learners():
    at = _goto(_app(), "S01")
    assert not any("teacher view" in str(i.value) for i in at.info)
    at.sidebar.radio(key="course_role").set_value("teacher").run()
    assert any("teacher view" in str(i.value) for i in at.info)
