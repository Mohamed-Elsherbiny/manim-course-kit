"""Public robot lesson, optionally connected to an isolated test classroom."""

from pathlib import Path
from uuid import UUID, uuid4

import requests
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from course_kit.registry import course_context
from course_kit.ui.app import run
from course_kit.ui.catalog import Course, run_catalog


def activity(activity_id):
    st.text_area("Try the correction on paper or write your reasoning here (practice only).", key=activity_id)


BASE = "https://tzhdaebdooeeidyztyos.supabase.co"
PUBLIC_KEY = "sb_publishable_h57McNhuPX2VP1j4m6eTEQ_7IQySwyF"
SCOPE = {"course": "robot_staging", "issuer": "supabase_robot"}


def api(route, data=None):
    headers = {"apikey": PUBLIC_KEY}
    token = st.session_state.get("robot_access")
    if token:
        headers["Authorization"] = "Bearer " + token
    response = requests.request(
        "GET" if data is None else "POST", BASE + route, headers=headers, json=data, timeout=10, allow_redirects=False
    )
    if response.status_code == 401 and token:
        st.session_state.clear()
        st.rerun()
    if not 200 <= response.status_code < 300:
        raise ValueError
    return response.json() if response.content else None


def private_panel():
    if "robot_access" not in st.session_state:
        with st.form("robot_login", clear_on_submit=True):
            st.subheader("Test classroom")
            st.caption("Use a dedicated robot test account. Guest practice requires no account.")
            email = st.text_input("Test account email")
            secret = st.text_input("Test account password", type="password")
            if st.form_submit_button("Sign in"):
                result = api("/auth/v1/token?grant_type=password", {"email": email.strip(), "password": secret})
                st.session_state.clear()
                st.session_state.robot_access = result["access_token"]
                st.rerun()
        return
    if st.button("Sign out"):
        try:
            api("/auth/v1/logout?scope=local", {})
        except (ValueError, requests.RequestException):
            pass
        st.session_state.clear()
        st.rerun()
    user = api("/auth/v1/user")
    if not user.get("email_confirmed_at") or user.get("is_anonymous"):
        raise ValueError
    uid = str(UUID(user["id"]))
    roles = api("/rest/v1/robot_members?select=kind&person=eq." + uid)
    if not roles:
        st.info("Ask your teacher to enroll this test user ID.")
        st.code(uid)
        return
    teacher = roles[0]["kind"] == "teacher"
    st.subheader("Instructor review" if teacher else "My classroom")
    if teacher:
        with st.form("enroll", clear_on_submit=True):
            learner = st.text_input("Confirmed learner user ID")
            if st.form_submit_button("Enroll learner"):
                api("/rest/v1/robot_members", {"person": str(UUID(learner)), "kind": "learner"})
                st.success("Learner enrolled.")
    else:
        with st.form("submit_robot", clear_on_submit=True):
            answer = st.text_area("What is the updated position? Explain your reasoning.", max_chars=2000)
            if st.form_submit_button("Submit written answer") and answer.strip():
                api(
                    "/rest/v1/kit_work",
                    dict(SCOPE, subject=uid, work_id=str(uuid4()), item="S01", version="1", answer=answer),
                )
                st.success("Answer saved.")
        if api("/rest/v1/kit_progress?select=chapter"):
            st.success("Chapter completed.")
        elif st.button("Save chapter completion"):
            api("/rest/v1/kit_progress", dict(SCOPE, subject=uid, chapter="S01", done=1))
            st.rerun()
    rows = api("/rest/v1/kit_work?select=subject,work_id,answer,created&order=created.desc")
    feedback = api("/rest/v1/kit_feedback?select=subject,work_id,comment&order=created.asc")
    if not rows:
        st.info("No submissions yet.")
    for row in rows:
        identity = (row["subject"], row["work_id"])
        with st.container(border=True):
            st.text(row["created"] + " · " + row["subject"])
            st.text(row["answer"])
            for item in feedback:
                if (item["subject"], item["work_id"]) == identity:
                    st.text("Teacher feedback · " + item["comment"])
            if teacher:
                with st.form(str(identity), clear_on_submit=True):
                    note = st.text_input("Feedback", max_chars=2000)
                    if st.form_submit_button("Return feedback") and note.strip():
                        api(
                            "/rest/v1/kit_feedback",
                            dict(
                                SCOPE,
                                subject=identity[0],
                                work_id=identity[1],
                                reviewer_issuer=SCOPE["issuer"],
                                reviewer_subject=uid,
                                grade="Reviewed",
                                comment=note,
                            ),
                        )
                        st.rerun()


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
    with st.sidebar:
        if "robot_access" not in st.session_state:
            st.info("Guest preview. Practice answers stay in this session.")
        if "robot_access" in st.session_state or st.toggle("Private classroom sign-in"):
            try:
                private_panel()
            except (ValueError, KeyError, requests.RequestException):
                st.error("Check the test account and connection. Refresh before retrying a save.")
