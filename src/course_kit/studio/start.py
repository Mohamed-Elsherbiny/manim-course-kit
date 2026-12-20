"""First lesson in Studio. Keep the offline exercise in memory until download."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from html import escape
from importlib.util import find_spec
from pathlib import Path

import streamlit as st

from course_kit.studio import materials, recovery
from course_kit.studio.launch import EDIT_ENV

EXAMPLE = {
    "title": "How much should we trust a sensor?",
    "goal": "Explain how the Kalman gain changes a position estimate.",
    "notes": "A robot predicts a position of 10 m. Its GPS reads 14 m.\n\n"
    "To correct the prediction, multiply the difference by the gain and add it to 10 m.",
    "question": "What is the corrected position when the gain is 0.25?",
    "answer": "11 m",
    "feedback": "The difference is 4 m. A quarter of that is 1 m, so the estimate becomes 11 m. "
    "Try the same calculation with a gain of 0.75.",
}
PRACTICE = {
    "title": "How far does a robot travel?",
    "goal": "Calculate distance at a constant speed.",
    "notes": "A robot moves in a straight line at two metres per second.\n"
    "Each second adds two metres to its distance.\n"
    "Multiply speed by elapsed time to find distance.",
    "question": "How far does the robot travel in three seconds?",
    "answer": "6 m",
    "feedback": "Two metres per second times three seconds gives six metres.",
}
TYPES = materials.TYPES


def worksheet(draft):
    """Self-contained, ungraded practice. No scripts, remote assets or teacher-only fields."""
    d = {key: escape(draft[key]) for key in EXAMPLE}
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{d["title"]}</title>
<style>
body{{margin:6vh auto;padding:0 6%;max-width:42rem;color:#162f38;font:1.13rem/1.6 system-ui;overflow-wrap:anywhere}}
h1{{line-height:1.16}} h2,summary{{color:#10665c}} p{{white-space:pre-wrap}}
textarea{{width:100%;font:inherit;box-sizing:border-box;padding:.6rem;border:1px solid #71898b;border-radius:.5rem}}
details{{margin:1rem 0;background:#edf7f4;padding:1rem;border-radius:.6rem}} summary{{cursor:pointer;font-weight:600}}
</style><main><h1>{d["title"]}</h1><p><strong>Goal</strong> · {d["goal"]}</p><p>{d["notes"]}</p>
<h2>Try it</h2><label for="response">{d["question"]}</label>
<textarea id="response" rows="3" placeholder="Write your reasoning here"></textarea>
<small>Your response stays on this page. It is not submitted or saved.</small>
<details><summary>Compare with the worked answer</summary><p><strong>{d["answer"]}</strong></p>
<p>{d["feedback"]}</p></details></main></html>"""


def missing_tools():
    missing = [tool for tool in ("git", "uv", "copilot") if not shutil.which(tool)]
    if not all(find_spec(name) for name in ("copier", "markitdown")):
        missing.append("Course Kit factory extra")
    return missing


def launch(plan):
    """Create an isolated workspace only after approval. Never run in an existing course."""
    if os.environ.get(EDIT_ENV) != "1":
        raise PermissionError("Editing is disabled.")
    parent = Path.home() / "Course Kit"
    parent.mkdir(exist_ok=True)
    job = Path(tempfile.mkdtemp(prefix="lesson-", dir=parent))
    source = job / "materials"
    source.mkdir()
    (source / "brief.md").write_text(plan["brief"], encoding="utf-8")
    for i, (ext, content) in enumerate(plan["files"]):
        if ext not in TYPES:
            raise ValueError("Unsupported material")
        materials.stage(
            content, source / f"source-{i + 1}.{ext}", None if isinstance(content, bytes) else plan["hashes"][i]
        )
    cmd = [
        sys.executable,
        "-m",
        "course_kit.cli",
        "new",
        str(source),
        str(job / "course"),
        "--no-open",
        "--title=" + plan["title"],
        "--lang",
        plan["lang"],
        "--strategy",
        plan["strategy"],
    ]
    if plan.get("model"):
        cmd.append("--model=" + plan["model"])
    if not plan["media"]:
        cmd.append("--no-media")
    with (job / "build.log").open("wb") as log:
        proc = subprocess.Popen(
            cmd,
            cwd=job,
            stdout=log,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            env={**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"},
        )
    return job, proc


def open_created(root):
    ss = st.session_state
    ss["studio_added"] = list(dict.fromkeys([*ss.get("studio_added", []), root]))
    ss["studio_course"] = root
    ss["studio_home"] = False
    ss["studio_guided"] = True
    ss.pop("first_job", None)


@st.fragment(run_every=3)
def monitor():
    job, proc = st.session_state.first_job
    code = proc.poll()
    st.header("First lesson")
    st.text(str(job))
    if code is None:
        st.info("Building in the background. Keep this tab open to follow progress.")
    elif code == 0 and (job / "course/content/course.json").is_file():
        st.success("Your course is ready. Review the first lesson before sharing it.")
        if st.button("Open my course", type="primary"):
            st.session_state["studio_created_course"] = str(job / "course")
            st.rerun()
    else:
        st.error("Generation stopped. Check the build log below. Your files remain in this folder.")
        if os.environ.get(EDIT_ENV) == "1":
            recovery.controls(job)
    with st.expander("Build log"):
        with (job / "build.log").open("rb") as log:
            log.seek(max(0, os.fstat(log.fileno()).st_size - 4000))
            st.code(log.read().decode("utf-8", errors="replace"), language=None)
    if code is not None and st.button("Start another lesson"):
        st.session_state.pop("first_job")
        st.rerun()


def review(plan):
    st.header("Review your course request")
    st.text(plan["brief"])
    st.text("Copilot model · " + (plan.get("model") or "Configured default"))
    st.text("Attachments: " + (", ".join(plan["names"]) or "None"))
    st.write(
        "Output", "Narrated draft video and activities" if plan["media"] else "Lesson and activities without video"
    )
    st.warning(
        "Copilot may receive your notes and attachments and use your plan allowance. "
        "The factory installs dependencies, runs generated code and makes local Git commits "
        "in a new folder under ~/Course Kit. Use trusted materials only."
    )

    missing = missing_tools()
    if missing:
        st.error("Missing tools — " + ", ".join(missing) + ". Use the offline exercise or finish setup.")
        st.caption("Install the missing tools and restart Studio. Sign in with copilot login before generating.")
    digest = hashlib.sha256(plan["brief"].encode())
    digest.update(str(plan["media"]).encode())
    digest.update(plan.get("model", "").encode())
    plan["hashes"] = []
    for name, (_, content) in zip(plan["names"], plan["files"], strict=True):
        digest.update(hashlib.sha256(name.encode()).digest())
        plan["hashes"].append(materials.fingerprint(content))
        digest.update(plan["hashes"][-1])
    digest = digest.hexdigest()
    if st.button("Approve and create course", key=f"approve_{digest}", disabled=bool(missing), type="primary"):
        try:
            st.session_state.first_job = launch(plan)
        except OSError as exc:
            st.error(f"Could not start the build. Check folder permissions and available space. {exc}")
        else:
            st.rerun()


def home():
    ss = st.session_state
    for key in EXAMPLE:
        widget = f"draft_{key}"
        if widget in ss:
            ss[widget] = ss[widget]
    st.title("Create a lesson")
    st.caption("Already have a project? Open a course folder in the sidebar.")
    if "first_job" in ss:
        monitor()
        return
    if not any(ss.get(f"draft_{k}") for k in EXAMPLE):
        if st.button("Try a sensor estimation example"):
            ss.update({f"draft_{key}": value for key, value in EXAMPLE.items()})
        elif st.button("Try a worked physics example"):
            ss.update({f"draft_{key}": value for key, value in PRACTICE.items()})
    else:
        with st.expander("Start over"):
            if st.button("Clear lesson text"):
                for key in list(ss):
                    if key.startswith(("quick_", "draft_", "guide_", "scene_", "extract_", "hold_", "art_")) or key in (
                        "timeline",
                        "timeline_rev",
                        "proposed_lines",
                    ):
                        ss.pop(key, None)
                st.rerun()
    if os.environ.get(EDIT_ENV) == "1" and recovery.failed_jobs() and st.toggle("Resume a failed generation"):
        recovery.history()
        return
    modes = ["Offline exercise", "Guided course", "Course with Copilot"]
    if os.environ.get(EDIT_ENV) == "1":
        modes.insert(0, "Quick course")
    mode = st.radio("What would you like to make?", modes, horizontal=True)
    if mode == "Quick course":
        from course_kit.studio.quick import wizard

        wizard({key: ss.get(f"draft_{key}", "") for key in EXAMPLE})
        return
    if mode == "Guided course" and os.environ.get(EDIT_ENV) == "1":
        from course_kit.studio.guided import restore

        restore()
    draft = {}
    st.header("1 · Your material")
    for key, label in [("title", "Lesson title"), ("goal", "What should students be able to do?")]:
        draft[key] = st.text_input(label, key=f"draft_{key}", max_chars=180).strip()
    draft["notes"] = st.text_area("Teaching notes", key="draft_notes", height=140).strip()
    if mode == "Offline exercise":
        st.header("2 · Practice")
        for key, label in [
            ("question", "Question"),
            ("answer", "Worked answer"),
            ("feedback", "Explain the reasoning"),
        ]:
            draft[key] = st.text_area(label, key=f"draft_{key}", height=80).strip()
        st.header("3 · Preview and share")
        if not all(draft.values()):
            st.info("Fill in each field or try the example above to preview your exercise.")
            return
        with st.container(border=True):
            for key in ("title", "goal", "notes", "question"):
                st.text(draft[key])
            with st.expander("Compare with the worked answer"):
                st.text(draft["answer"])
                st.text(draft["feedback"])
        st.download_button("Download offline exercise", worksheet(draft), "exercise.html", "text/html", type="primary")
        st.caption("Send this file to students. It includes the solution for self-study. No responses are collected.")
        return
    if os.environ.get(EDIT_ENV) != "1":
        st.info("To create a course, restart with course-kit studio --edit. You can still make an offline exercise.")
        return
    if mode == "Guided course":
        from course_kit.studio.guided import editor

        editor(draft)
        return
    try:
        names, uploads = materials.choose(draft)
    except (ValueError, OSError) as exc:
        st.error(str(exc))
        return
    st.header("2 · Plan the lesson")
    audience = st.text_input("Who is this for?", placeholder="Second-year engineering students")
    lang = st.selectbox("Course language", ["English", "French"])
    strategies = {
        "Predict, watch, explore and reflect": "pwer",
        "Worked examples": "worked_examples",
        "Inquiry": "inquiry",
    }
    style = st.selectbox("Teaching approach", list(strategies))
    model = recovery.picker("new_copilot_model")
    media = st.checkbox("Include a narrated draft video (requires the rendering and voice tools)")
    st.header("3 · Review and create")
    with st.container():
        if not st.checkbox("Review this request before creating the course"):
            return
        if not draft["title"] or not draft["goal"] or not audience.strip() or not (draft["notes"] or uploads):
            st.error("Add a title, goal, audience and either notes or a file.")
            return
        brief = (
            f"Title: {draft['title']}\nAudience: {audience}\nGoal: {draft['goal']}\n"
            f"Language: {lang}\nApproach: {style}\n\n{draft['notes']}"
        )
        plan = dict(
            brief=brief,
            title=draft["title"],
            lang="en" if lang == "English" else "fr",
            strategy=strategies[style],
            media=media,
            model=model.strip(),
            names=names,
            files=[(Path(name).suffix[1:].lower(), f) for name, f in zip(names, uploads, strict=True)],
        )
        try:
            review(plan)
        except OSError as exc:
            st.error(str(exc))
