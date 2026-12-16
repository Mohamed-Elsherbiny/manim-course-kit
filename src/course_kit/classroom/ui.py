"""Optional OIDC controls for the Streamlit application."""

import streamlit as st

from .service import Classroom, Identity, identity


def account_page(room: Classroom, course) -> bool:
    if room.course != course.course_id:
        raise ValueError("Classroom configuration belongs to a different course.")
    viewer = identity(st.user.to_dict())
    if viewer is None:
        st.sidebar.button("Sign in", on_click=st.login)
    else:
        st.sidebar.caption(f"Signed in as {room.role(viewer)}")
        st.sidebar.button("Sign out", on_click=st.logout)
    return False


def reviewers(config: dict, course_id: str) -> frozenset[Identity]:
    return frozenset(Identity(entry["issuer"], entry["subject"]) for entry in config.get(course_id, []))


def classroom_hooks(course):
    """Call from the course entry point before run(). Missing configuration keeps guest mode."""
    from functools import partial

    from streamlit.errors import StreamlitSecretNotFoundError

    from course_kit.ui.extensions import AppHooks

    from .service import Database

    try:
        config = st.secrets.get("classroom", {})
    except StreamlitSecretNotFoundError:
        return AppHooks()
    if not config or "auth" not in st.secrets:
        return AppHooks()
    db = Database(config["database_url"])
    room = Classroom(db, course.course_id, reviewers(config.get("reviewers", {}), course.course_id))
    return AppHooks(account_page=partial(account_page, room))
