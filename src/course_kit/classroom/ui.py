"""Optional OIDC controls for the Streamlit application."""

import hashlib
import json
from collections import Counter
from uuid import uuid4

import streamlit as st

from course_kit.ui.code_runner import code_runner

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
        if st.sidebar.checkbox("My submissions", key=f"mine_{course.course_id}"):
            st.title("My submissions")
            rows = room.mine(viewer)
            attempts = Counter(row[1] for row in rows)
            if not rows:
                st.info("No submissions yet.")
            for _, item, version, answer, created in rows:
                st.subheader(f"{item} · Attempt {attempts[item]}")
                attempts[item] -= 1
                st.caption(f"{created} · Version {version[:10]}")
                st.code(answer, language=None)
            return True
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
    viewer = identity(st.user.to_dict())
    account = partial(account_page, room)
    if viewer is None:
        return AppHooks(account_page=account)
    controls = SubmissionControls(room, viewer)
    return AppHooks(
        account_page=account,
        editor=controls.editor,
        after_exercise=controls.exercise,
        after_chapter=controls.reflection,
    )


class SubmissionControls:
    def __init__(self, room, viewer):
        self.room = room
        self.viewer = viewer

    def key(self, item):
        return f"work:{self.room.course}:{self.viewer.issuer}:{self.viewer.subject}:{item}"

    def preview(self, item, question, answer):
        if not answer.strip():
            st.warning("Enter an answer before submitting.")
            st.session_state.pop(self.key(item), None)
            return
        version = hashlib.sha256(json.dumps(question, sort_keys=True).encode()).hexdigest()
        st.session_state[self.key(item)] = (str(uuid4()), version, answer)

    def confirm(self, item):
        key = self.key(item)
        pending = st.session_state.get(key)
        if not pending:
            return
        work_id, version, answer = pending
        st.caption("Review the exact answer that will be saved.")
        st.code(answer, language=None)
        if st.button("Confirm submission", key=f"confirm_{work_id}"):
            self.room.submit(self.viewer, work_id, item, version, answer)
            del st.session_state[key]
            st.success("Submission saved.")
        elif st.button("Cancel", key=f"cancel_{work_id}"):
            del st.session_state[key]
            st.rerun()

    def editor(self, course, ch, ex, **kwargs):
        kwargs["labels"] = {**kwargs["labels"], "snapshot": "Submit"}
        value = code_runner(**kwargs)
        item = f"{ch.part_id}/{ch.id}/code/{ex['id']}"
        event_key = self.key(item) + ":event"
        if isinstance(value, dict) and value.get("action") == "submit" and value.get("event"):
            if value["event"] != st.session_state.get(event_key) and isinstance(value.get("code"), str):
                self.preview(item, ex, value["code"])
                st.session_state[event_key] = value["event"]
        return value

    def exercise(self, course, ch, ex):
        self.confirm(f"{ch.part_id}/{ch.id}/code/{ex['id']}")

    def reflection(self, part, ch):
        from course_kit.registry import project_root

        path = project_root() / "content" / "submissions.json"
        if not path.is_file():
            return
        question = json.loads(path.read_text(encoding="utf-8"))["chapters"].get(ch.id)
        if not question:
            return
        item = f"{part.part_id}/{ch.id}/reflection"
        st.subheader("Written reflection")
        for criterion in question.get("criteria", []):
            st.write(criterion)
        answer = st.text_area(question["prompt"], key=self.key(item) + ":draft")
        if st.button("Preview reflection", key=self.key(item) + ":preview"):
            self.preview(item, question, answer)
        self.confirm(item)
