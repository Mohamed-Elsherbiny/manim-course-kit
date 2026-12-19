"""Public robot lesson, optionally connected to an isolated test classroom."""

from pathlib import Path

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from course_kit.registry import course_context
from course_kit.ui.app import run
from course_kit.ui.catalog import Course, run_catalog


def activity(activity_id):
    st.text_area("Try the correction on paper or write your reasoning here (practice only).", key=activity_id)


root = Path(__file__).resolve().parent
try:
    configured = "classroom" in st.secrets
except StreamlitSecretNotFoundError:
    configured = False

if configured:
    run_catalog([Course(root, activity, access="enrolled")], title="Robot classroom · test accounts only")
else:
    with course_context(root):
        run(activity)
    st.sidebar.info("Guest preview. No answers are sent to a classroom database.")
