"""Discover Copilot models and resume local Studio preview builds."""

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

import streamlit as st

from course_kit.studio.launch import EDIT_ENV


async def discover():
    proc = await asyncio.create_subprocess_exec(
        "copilot", "--server", "--stdio", stdin=-1, stdout=-1, stderr=subprocess.DEVNULL
    )
    try:
        body = b'{"jsonrpc":"2.0","id":1,"method":"models.list","params":{}}'
        proc.stdin.write(f"Content-Length: {len(body)}\r\n\r\n".encode() + body)
        await proc.stdin.drain()
        while True:
            header = await proc.stdout.readuntil(b"\r\n\r\n")
            size = int(header.split(b":", 1)[1].splitlines()[0])
            if not 0 < size <= 4000000:
                return []
            response = json.loads(await proc.stdout.readexactly(size))
            if response.get("id") == 1:
                return sorted({m["id"] for m in response["result"]["models"] if m.get("id") and m["id"] != "auto"})
    finally:
        proc.stdin.close()
        if proc.returncode is None:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
        await proc.wait()
        await asyncio.sleep(0)


def picker(key):
    if st.button("Refresh models", key=key + "_reload") or "copilot_choices" not in st.session_state:
        try:
            st.session_state.copilot_choices = asyncio.run(asyncio.wait_for(discover(), timeout=3))
        except (OSError, ValueError, KeyError, TypeError, EOFError, IndexError, asyncio.LimitOverrunError):
            st.session_state.copilot_choices = []
    models = st.session_state.copilot_choices
    if not models:
        st.caption("Model list unavailable. Check Copilot sign-in and refresh, or use the default or Auto.")
    return st.selectbox(
        "Copilot model",
        ["", "auto", *models],
        format_func=lambda x: {"": "Configured default", "auto": "Auto"}.get(x, x),
        key=key,
    )


def failed_jobs():
    jobs = []
    for job in (Path.home() / "Course Kit").glob("lesson-*"):
        try:
            if job.is_symlink() or not (job / "materials/brief.md").is_file():
                continue
            with (job / "build.log").open("rb") as log:
                log.seek(max(0, os.fstat(log.fileno()).st_size - 8192))
                tail = log.read().split(b"--- Studio retry ---")[-1]
            if b"stopped:" in tail and b"Preview ready" not in tail:
                jobs.append(job)
        except OSError:
            continue
    return sorted(jobs, key=lambda p: (p / "build.log").stat().st_mtime, reverse=True)


def retry(job, model):
    if os.environ.get(EDIT_ENV) != "1":
        raise PermissionError("Editing is disabled.")
    if job.parent != Path.home() / "Course Kit" or job.is_symlink() or not job.name.startswith("lesson-"):
        raise ValueError("Invalid Studio folder.")
    source = job / "materials"
    course = job / "course"
    if not (course / "content/course.json").is_file() or source.is_symlink() or course.is_symlink():
        raise ValueError("This job needs an existing course and original materials.")
    cmd = [sys.executable, "-m", "course_kit.cli", "new", str(source), str(course), "--no-open", "--model=" + model]
    with (job / "build.log").open("ab", buffering=0) as log:
        proc = subprocess.Popen(
            cmd,
            cwd=job,
            stdout=log,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            env={**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"},
        )
        log.write(b"\n--- Studio retry ---\n")
    return job, proc


def controls(job):
    model = picker("retry_" + job.name)
    st.caption(
        "Retry uses the original materials and saved build settings. "
        "Copilot may receive those files and use your allowance. "
        "Only retry trusted projects that are no longer running."
    )
    if st.button("Retry generation", type="primary"):
        try:
            st.session_state.first_job = retry(job, model)
        except (OSError, ValueError) as exc:
            st.error(str(exc))
        else:
            st.rerun()


def history():
    jobs = failed_jobs()
    if jobs:
        with st.container():
            job = st.selectbox("Saved job", jobs, format_func=lambda path: path.name)
            st.text(str(job))
            with (job / "materials/brief.md").open(encoding="utf8", errors="replace") as brief:
                st.text(brief.readline(240))
            controls(job)
