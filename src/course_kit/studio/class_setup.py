"""Upgrade a standard Quick lesson and rehearse independently of real credentials."""

import hashlib
import json
import subprocess
import tempfile
from pathlib import Path
from uuid import uuid4

import streamlit as st

from course_kit.classroom.service import Classroom, Database, Identity
from course_kit.lesson_builder import PLAYER
from course_kit.registry import load_course

PROJECT = """[project]
name = "classroom-lesson"
version = "0.1.0"
requires-python = ">=3.12,<3.13"
dependencies = [
  "manim-course-kit[classroom] @ git+https://github.com/Mohamed-Elsherbiny/manim-course-kit.git@86d54bf1cdd1963563189a0ffb8bca13e00052fa"
]
"""
APP = PLAYER.replace(
    "run(activity)",
    """from course_kit.classroom.ui import classroom_hooks
from course_kit.registry import load_course

run(activity, hooks=classroom_hooks(load_course()))""",
)
IGNORE = """.streamlit/
.env*
*.sqlite*
*.db*
.venv/
__pycache__/
build/
*.zip
assets/audio/
models/
"""


def proposal(root):
    root = Path(root)
    if (root / "content").is_symlink():
        raise ValueError("Choose a regular content directory.")
    lesson = json.loads((root / "content/part01/lesson.json").read_text(encoding="utf-8"))
    question = lesson["chapters"][0]["reflection"]["question"]
    prompt = {
        "chapters": {"S01": {"prompt": question + " Explain your reasoning.", "criteria": ["Justify your answer."]}}
    }
    files = {
        "pyproject.toml": PROJECT,
        ".gitignore": IGNORE,
        "content/submissions.json": json.dumps(prompt, indent=2) + "\n",
        "streamlit_app.py": APP,
    }
    changes = {}
    for name, value in files.items():
        path = root / name
        if path.is_symlink():
            raise ValueError("Use regular project files.")
        if path.exists():
            old = path.read_text(encoding="utf-8")
            if old == value:
                continue
            if name != "streamlit_app.py" or old != PLAYER:
                raise ValueError(f"Custom {name} preserved. Use the advanced deployment guide.")
        changes[name] = value
    lock = root / "uv.lock"
    if lock.is_symlink() or (lock.exists() and changes):
        raise ValueError("Existing lock file preserved. Review this project manually.")
    if not lock.exists():
        changes["uv.lock"] = "Resolve pinned classroom dependencies with uv"
    return changes


def apply(root, expected):
    if not expected or proposal(root) != expected:
        raise ValueError("Project changed. Preview setup again.")
    with tempfile.TemporaryDirectory() as work:
        stage = Path(work)
        (stage / "pyproject.toml").write_text(PROJECT, encoding="utf-8")
        try:
            subprocess.run(["uv", "lock", "--no-config"], cwd=stage, capture_output=True, timeout=180, check=True)
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError("Could not lock dependencies. Check uv, Git and internet access, then retry.") from exc
        lock = (stage / "uv.lock").read_text(encoding="utf-8")
    if proposal(root) != expected:
        raise ValueError("Project changed during setup. Preview again.")
    created = []
    try:
        for name, value in expected.items():
            if name == "streamlit_app.py":
                continue
            path = root / name
            with path.open("x", encoding="utf-8") as f:
                created.append(path)
                f.write(lock if name == "uv.lock" else value)
        if "streamlit_app.py" in expected:
            from course_kit.deploy_cli import _write

            _write(root / "streamlit_app.py", APP)
    except OSError:
        for path in created:
            path.unlink(missing_ok=True)
        raise


def practice(root):
    course = load_course(root)
    key = hashlib.sha256(str(root.resolve()).encode()).hexdigest()[:20]
    folder = Path.home() / ".local/share/course-kit/rehearsals"
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    db = Database(folder / (key + ".sqlite"))
    db.migrate()
    teacher = Identity("demo", "Teacher")
    room = Classroom(db, course.course_id, frozenset({teacher}))
    who = st.radio("Try a role", ["Student A", "Student B", "Teacher"], horizontal=True, key="role" + key)
    viewer = Identity("demo", who)
    if viewer == teacher:
        rows = room.review(teacher)
        if not rows:
            st.info("Switch to Student A and submit an answer first.")
        for issuer, subject, work, _item, _version, answer, date in rows:
            st.text(f"{subject} · {date}\n{answer}")
            note = st.text_input("Feedback", key="feedback" + work)
            if st.button("Return feedback", key="return" + work, disabled=not note.strip()):
                room.add_feedback(teacher, Identity(issuer, subject), work, "Reviewed", note)
                st.success("Feedback saved. Switch to the learner to read it.")
        st.download_button("Download rehearsal gradebook", room.gradebook(teacher), "practice.csv", "text/csv")
        return
    q = json.loads((root / "content/part01/lesson.json").read_text(encoding="utf-8"))["chapters"][0]["reflection"][
        "question"
    ]
    answer = st.text_area(q + " Explain your reasoning.", key=key + who)
    token = key + who + hashlib.sha256((q + answer).encode()).hexdigest()
    if st.button("Submit practice answer", disabled=not answer.strip()):
        room.submit(
            viewer,
            st.session_state.setdefault(token, uuid4().hex),
            "part01/S01/reflection",
            hashlib.sha256(q.encode()).hexdigest(),
            answer,
        )
        room.save_progress(viewer, "part01/S01", True)
    history = room.feedback(viewer)
    for work, _, _, response, date in room.mine(viewer):
        st.text(f"{date} · {response}")
        for grade, note, _ in history.get((viewer, work), []):
            st.text(f"{grade} · {note}")


def panel(root):
    with st.expander("Set up my classroom"):
        st.caption("The website ZIP is for practice only. Use this rehearsal to try saved work before publishing.")
        if st.checkbox("Start local SQLite rehearsal · fictional answers only", key="practice" + str(root)):
            practice(root)
        st.subheader("Prepare the online classroom")
        st.caption("Requires Git, uv and internet. This step only prepares files locally.")
        try:
            changes = proposal(root)
            if changes:
                for name, value in changes.items():
                    st.text(name)
                    st.code(value)
                if st.button(
                    "Approve files and prepare classroom",
                    key="upgrade" + str(root) + hashlib.sha256(repr(changes).encode()).hexdigest(),
                ):
                    apply(root, changes)
                    st.rerun()
            else:
                st.success("Project prepared. Open course → Share → Classroom to connect sign-in and storage.")
        except (ValueError, OSError) as exc:
            st.warning(str(exc))
