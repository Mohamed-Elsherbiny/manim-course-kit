"""The course's own learner app, started on request from Studio (never on open, never on a rerun).

It runs as the course runs it (``uv run --frozen streamlit run streamlit_app.py`` in the course folder,
or this interpreter for a course without its own environment) on a free port, detached; its PID and
port are kept in ``build/studio/services/learner.json`` so Studio can show and stop it.
"""

from __future__ import annotations

import json
import socket
import subprocess
import sys
import time
from pathlib import Path

from course_kit.orchestration import _proc

SERVICE = Path("build") / "studio" / "services" / "learner.json"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def app_file(root: Path) -> str | None:
    for name in ("streamlit_app.py", "app.py"):
        if (root / name).is_file():
            return name
    return None


def command(root: Path, port: int) -> list[str]:
    from course_kit.orchestration.commands import has_own_environment

    script = app_file(root) or "streamlit_app.py"
    flags = [
        "--server.address",
        "localhost",
        "--server.port",
        str(port),
        "--server.headless",
        "true",
        "--browser.gatherUsageStats",
        "false",
    ]
    if has_own_environment(root):
        return ["uv", "run", "--frozen", "streamlit", "run", script, *flags]
    return [sys.executable, "-m", "streamlit", "run", script, *flags]


def status(root: Path) -> dict | None:
    """The running learner app (``{"pid", "port", "url", "started"}``), or ``None``."""
    path = Path(root) / SERVICE
    try:
        info = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return info if _proc.alive(info.get("pid"), info.get("token")) else None


def start(root: Path, launcher=None) -> dict:
    root = Path(root)
    running = status(root)
    if running:
        return running
    port = free_port()
    from course_kit.orchestration.commands import environment

    log_path = root / SERVICE.with_name("learner.log")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    if launcher is not None:
        pid = launcher(command(root, port), root)
    else:
        with log_path.open("w", encoding="utf-8") as log:
            pid = subprocess.Popen(
                command(root, port), cwd=root, env=environment(root), stdout=log, stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL, **_proc.detached_flags(),
            ).pid  # fmt: skip
    info = {
        "pid": pid,
        "token": _proc.start_token(pid),
        "port": port,
        "url": f"http://localhost:{port}",
        "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    (root / SERVICE).write_text(json.dumps(info), encoding="utf-8")
    return info


def stop(root: Path) -> None:
    path = Path(root) / SERVICE
    try:
        info = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    _proc.kill_tree(info.get("pid"), info.get("token"))
    path.unlink(missing_ok=True)
