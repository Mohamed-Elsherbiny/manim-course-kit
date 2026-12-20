"""``course-kit studio``: start Course Studio, the local authoring app (a separate Streamlit process).

    course-kit studio [--course DIR ...] [--port 8601] [--edit] [--no-browser]

Studio opens courses read-only. With ``--edit`` an author can enable editing per course in the app:
validated field and cue edits, AI proposals and approved builds (every change is previewed, then
approved by its digest). Studio never imports course code and is never needed by a course's own
app (``uv run streamlit run streamlit_app.py``), which keeps running on its own port.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

COURSES_ENV = "COURSE_KIT_STUDIO_COURSES"
EDIT_ENV = "COURSE_KIT_STUDIO_EDIT"
DEFAULT_PORT = 8601
APP = Path(__file__).resolve().parent / "app.py"


def studio_command(port: int, headless: bool) -> list[str]:
    return [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        str(APP),
        "--server.address",
        "localhost",  # local only: an editing Studio can start jobs
        "--server.port",
        str(port),
        "--server.headless",
        "true" if headless else "false",
        "--browser.gatherUsageStats",
        "false",
    ]


def studio_environment(courses: list[Path], edit: bool) -> dict[str, str]:
    env = {**os.environ, COURSES_ENV: os.pathsep.join(str(c) for c in courses), EDIT_ENV: "1" if edit else ""}
    env.setdefault("STREAMLIT_SERVER_MAX_UPLOAD_SIZE", "500")
    env.pop("COURSE_ROOT", None)  # Studio passes explicit roots; never an implicit course
    return env


def _default_courses(args) -> list[Path]:
    if args.course:
        return [Path(c).resolve() for c in args.course]
    here = Path.cwd().resolve()
    for folder in (here, *here.parents):
        if (folder / "content" / "course.json").is_file():
            return [folder]
    return []


def cmd_studio(args) -> int:
    courses = _default_courses(args)
    missing = [c for c in courses if not (c / "content" / "course.json").is_file()]
    if missing:
        print(f"not a course folder (no content/course.json): {', '.join(map(str, missing))}")
        return 2
    try:
        import streamlit  # noqa: F401
    except ImportError:
        print("Course Studio needs Streamlit in this environment")
        return 2
    print(f"Course Studio on http://localhost:{args.port} ({'editing allowed' if args.edit else 'read-only'})")
    proc = subprocess.run(
        studio_command(args.port, args.no_browser), cwd=APP.parent, env=studio_environment(courses, args.edit)
    )
    return proc.returncode


def add_parsers(sub) -> None:
    p = sub.add_parser("studio", help="start Course Studio, the local authoring app (read-only unless --edit)")
    p.add_argument("--course", action="append", help="course folder (repeatable); default: the current course")
    p.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"default {DEFAULT_PORT} (course apps use 8501)")
    p.add_argument("--edit", action="store_true", help="allow editing (enabled per course inside the app)")
    p.add_argument("--no-browser", action="store_true", help="do not open a browser window")
    p.set_defaults(func=cmd_studio)
