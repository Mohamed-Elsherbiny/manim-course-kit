"""Fixture Streamlit app: the course_kit shell with a trivial activity renderer."""

import streamlit as st

from course_kit.ui import state
from course_kit.ui.app import run


def render_lab(activity_id: str) -> None:
    key = f"{activity_id.lower()}_count"
    state.init(key, 0)
    st.button(
        "Press",
        key=f"{activity_id.lower()}_press",
        on_click=lambda: st.session_state.update({key: st.session_state[key] + 1}),
    )
    st.write(f"Activity {activity_id} pressed {st.session_state[key]} times")


run(render_lab)
