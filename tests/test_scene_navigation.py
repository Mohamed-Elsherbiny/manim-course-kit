from streamlit.testing.v1 import AppTest


def test_move_duplicate_and_undo(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    app = AppTest.from_string(
        """
import streamlit as st
from course_kit.studio.guided import timeline
st.session_state.setdefault("timeline", [dict(text=t, pause=2.0) for t in ("One", "Two")])
timeline()
"""
    ).run(timeout=30)

    def click(name):
        next(b for b in app.button if b.label == name).click()
        app.run(timeout=30)
        assert not app.exception
        return [c["text"] for c in app.session_state["timeline"]]

    assert not app.exception
    assert "WEBVTT" in app.code[0].value
    assert click("Move down") == ["Two", "One"]
    assert click("Duplicate scene") == ["Two", "Two", "One"]
    assert click("Undo") == ["Two", "One"]
    assert click("Undo") == ["One", "Two"]
