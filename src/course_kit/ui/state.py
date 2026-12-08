"""Streamlit Session State helpers shared by the lesson shell and course activities.

Initialize every widget key with :func:`init` before creating the widget (and do not pass
``value=`` as well); change widget values only in callbacks.
"""

from __future__ import annotations

import streamlit as st

_REGISTRY = "_persist_keys"


def init(key: str, default) -> None:
    """Initialize a learner setting before its widget is created (no ``value=`` needed)."""
    if key not in st.session_state:
        st.session_state[key] = default
    st.session_state.setdefault(_REGISTRY, set()).add(key)


def register(key: str) -> None:
    """Persist a widget key across navigation without assigning a default."""
    st.session_state.setdefault(_REGISTRY, set()).add(key)


def keep_widget_state() -> None:
    """Re-assign registered keys so settings survive chapter navigation.

    Streamlit drops the state of widgets that are not rendered in a run; copying the
    value back at the top of the script (before any widget exists) keeps it.
    """
    for key in list(st.session_state.get(_REGISTRY, ())):
        if key in st.session_state:
            st.session_state[key] = st.session_state[key]


def clear_prefix(prefix: str) -> None:
    for key in [k for k in st.session_state.keys() if str(k).startswith(prefix)]:
        del st.session_state[key]


def teacher_mode() -> bool:
    """Session-local role switch; it reveals instructor material (not access control)."""
    return st.session_state.get("course_role") == "teacher"
