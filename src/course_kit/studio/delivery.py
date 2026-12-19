"""Publish a reviewed Quick course to an empty GitHub repository."""

import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import streamlit as st

from course_kit.registry import load_course
from course_kit.studio.class_setup import APP

FILES = (
    "cloud/requirements.txt",
    "cloud/streamlit_app.py",
    "streamlit_app.py",
    "content/course.json",
    "content/submissions.json",
    "content/part01/lesson.json",
    "content/part01/narration/S01.json",
    "assets/video/part01/S01.mp4",
    "assets/captions/part01/S01.vtt",
    "assets/captions/part01/S01_timing.json",
)


def destination(repo):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}/[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,99}", repo) or repo.endswith(
        ".git"
    ):
        raise ValueError("Enter the GitHub owner and repository as owner/course-name.")
    return "https://github.com/" + repo


def snapshot(root, repo):
    digest = hashlib.sha256(destination(repo).encode())
    data = {}
    for name in FILES:
        path = root / name
        if not path.is_file() or path.resolve() != root.resolve() / name or not path.stat().st_size:
            raise ValueError(f"Prepare cloud files and render the lesson first. Check {name}.")
        if path.stat().st_size >= 100_000_000:
            raise ValueError("This file is too large for the small demo upload. Use external media hosting.")
        content = path.read_bytes()
        if name == "streamlit_app.py" and content.decode().replace("\r\n", "\n") != APP:
            raise ValueError("First upload supports a standard Quick classroom only. Use the deployment guide.")
        if name.endswith((".txt", ".py", ".json")) and re.search(
            rb"(?i)(postgres(?:ql)?://|https?://[^/\s]+@|sb_secret_|BEGIN PRIVATE KEY)", content
        ):
            raise ValueError(f"Check {name} for credentials before publication.")
        data[name] = content
        digest.update(hashlib.sha256(content).digest())
    lesson = json.loads(data["content/course.json"])
    if list(lesson["parts"]) != ["part01"] or len(json.loads(data["content/part01/lesson.json"])["chapters"]) != 1:
        raise ValueError("Use the full publication guide for multi-lesson courses.")
    return digest.hexdigest(), data


def git(cwd, *args):
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=dict(os.environ, GIT_TERMINAL_PROMPT="0"),
        capture_output=True,
        timeout=120,
        stdin=subprocess.DEVNULL,
    )
    if result.returncode:
        raise ValueError("Git failed. Check your GitHub access and inspect the repository before retrying.")
    return result.stdout.strip()


def upload(root, repo, approval):
    digest, data = snapshot(root, repo)
    if approval != digest:
        raise ValueError("Files changed. Review the upload again.")
    remote = destination(repo) + ".git"
    with tempfile.TemporaryDirectory() as work:
        folder = Path(work)
        if git(folder, "ls-remote", "--heads", remote):
            raise ValueError("This repository already has branches. Use an empty repository.")
        git(folder, "init", "-b", "main")
        for name, value in data.items():
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(value)
        git(folder, "add", "-f", "--", *FILES)
        git(
            folder,
            "-c",
            "user.name=Course Studio",
            "-c",
            "user.email=studio@example.invalid",
            "commit",
            "-m",
            "Publish reviewed lesson",
        )
        head = git(folder, "rev-parse", "HEAD")
        git(folder, "push", "--force-with-lease=refs/heads/main:", remote, "HEAD:refs/heads/main")
        if git(folder, "ls-remote", remote, "refs/heads/main").split()[:1] != [head]:
            raise ValueError("Inspect GitHub before retrying. Could not confirm the remote revision.")
        return head.decode()


def account(root, url, codes):
    st.subheader("2 · Connect sign-in and storage")
    st.markdown(
        "[Create a Supabase project](https://supabase.com/dashboard/new) or use a separate test project. "
        "Review pricing there. In Connect, copy the PostgreSQL session pooler URI privately."
    )
    project = st.text_input("Supabase project reference (optional)", key="provider_" + str(root)).strip()
    if project and not re.fullmatch("[a-z0-9]{20}", project):
        st.warning("Use the 20-character project reference only.")
        return
    if project:
        st.link_button("Open project", f"https://supabase.com/dashboard/project/{project}")
    cid = json.dumps(load_course(root).course_id)
    if codes:
        st.caption(
            "Provision test users first. Set the email template to show the code. Use the teacher’s Auth user ID."
        )
        ref = project or "PROJECT_REF"
        auth = ""
        provider = f'[classroom.email_codes]\nproject = "{ref}"\npublishable_key = "REPLACE_WITH_PUBLISHABLE_KEY"\n'
        issuer = f"https://{ref}.supabase.co/auth/v1"
    else:
        issuer = "https://accounts.google.com"
        provider = ""
        st.markdown(
            "[Register a Google web client](https://console.cloud.google.com/apis/credentials) with this redirect URI."
        )
        st.code(url + "/oauth2callback")
        auth = f'''[auth]
redirect_uri = "{url}/oauth2callback"
cookie_secret = "REPLACE_WITH_RANDOM_SECRET"
client_id = "REPLACE_WITH_CLIENT_ID"
client_secret = "REPLACE_WITH_CLIENT_SECRET"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
'''
    st.caption(
        "Replace placeholders privately in .streamlit/secrets.toml outside version control. "
        "Copy settings into Streamlit Secrets separately. Use the verified teacher subject, never an email."
    )
    st.code(
        auth
        + f'''[classroom]
database_url = "REPLACE_WITH_POSTGRES_URI"
{provider}
[[classroom.reviewers.{cid}]]
issuer = "{issuer}"
subject = "REPLACE_WITH_INSTRUCTOR_SUBJECT"

[classroom.courses.{cid}]
save_progress = true''',
        language="toml",
    )
    st.warning(
        "Standard Quick classrooms allow signed-in learners. Restrict access at the provider before inviting students."
    )


def deliver(root, url):
    st.subheader("4 · Publish and verify")
    st.markdown(
        "For a first Quick classroom, [create an empty GitHub repository](https://github.com/new). "
        "Check its visibility and sign in to Git locally. For updates use the [connected branch guide]"
        "(https://github.com/Mohamed-Elsherbiny/manim-course-kit/blob/main/docs/streamlit-cloud.md)."
    )
    repo = st.text_input("GitHub repository", placeholder="owner/course-name", key="repo_" + str(root)).strip()
    if not repo:
        return
    try:
        base = destination(repo)
        if url and st.checkbox("Review first upload", key="review_" + str(root) + repo):
            digest, data = snapshot(root, repo)
            st.caption(
                "This creates main with the listed files, including questions and feedback. "
                "Anyone with repository access can read them. Your local folder stays independent."
            )
            for name, value in data.items():
                with st.expander(f"{name} · {len(value):,} bytes"):
                    if name.endswith(".mp4"):
                        st.video(value)
                    else:
                        st.code(value.decode())
            if st.button("Publish these files to " + repo, key="first_" + digest):
                st.success("GitHub verified revision " + upload(root, repo, digest))
        st.write("In Community Cloud, choose Create app → Paste GitHub URL. Choose Python 3.12.")
        st.code(base + "/blob/main/cloud/streamlit_app.py")
        st.link_button("Deploy on Streamlit", "https://share.streamlit.io/")
        if url:
            st.link_button("Open student view", url)
            st.caption("Manual checks for this session. A GitHub upload alone does not confirm deployment.")
            checks = [
                st.checkbox(label, key=str(root) + url + repo + label)
                for label in (
                    "New lesson plays with captions and seeking",
                    "Learner A submits and sees saved work after restart",
                    "Learner B cannot read A’s answers",
                    "Reviewer returns feedback and A sees it",
                )
            ]
            st.progress(sum(checks) / len(checks), text=f"{sum(checks)} of 4 checks confirmed by you")
    except (ValueError, OSError, subprocess.TimeoutExpired, KeyError) as exc:
        st.warning(
            str(exc)
            if isinstance(exc, ValueError) and not isinstance(exc, UnicodeError)
            else "Check local files and Git access."
        )


def verify_storage(db):
    """Check all three storage tables and roll back the temporary records."""
    from uuid import uuid4

    class Verified(Exception):
        pass

    key = uuid4().hex
    try:
        with db.transaction() as conn:

            def execute(sql, *args):
                return db.execute(conn, sql, args)

            execute(
                "INSERT INTO kit_work VALUES (?,?,?,?,?,?,?,?)",
                key,
                "test",
                "learner",
                "one",
                "reflection",
                "v1",
                "ok",
                "2026-01-01",
            )
            execute(
                "INSERT INTO kit_feedback VALUES (?,?,?,?,?,?,?,?,?)",
                key,
                "test",
                "learner",
                "one",
                "test",
                "teacher",
                "ok",
                "ok",
                "2026-01-01",
            )
            execute("INSERT INTO kit_progress VALUES (?,?,?,?,?)", key, "test", "learner", "S01", 1)
            row = execute(
                "SELECT count(*) FROM kit_work JOIN kit_feedback USING(course,issuer,subject,work_id) "
                "JOIN kit_progress USING(course,issuer,subject) WHERE course=? AND done=1",
                key,
            ).fetchone()
            if row[0] != 1:
                raise ValueError("Check database permissions.")
            raise Verified
    except Verified:
        return
    raise ValueError("Could not verify storage.")
