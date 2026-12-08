"""Agent workspaces: a Git worktree of the course, outside it, where an agent can edit freely.

The worktree starts at the course's ``HEAD`` and then receives the course's uncommitted state (modified,
added and deleted files, ignored files excepted), so the agent sees what the author sees. Worktrees
live under ``%LOCALAPPDATA%/course-kit/worktrees`` (or ``$COURSE_KIT_WORKTREES``), never inside the
course, so the course's own tools never collect them. Commands in the worktree reuse the course's
environment (``.venv``) without syncing it, with the worktree's ``src`` first on the import path.
"""

from __future__ import annotations

import contextlib
import hashlib
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

WORKTREES_ENV = "COURSE_KIT_WORKTREES"


class WorkspaceError(RuntimeError):
    """A workspace cannot be created or removed (the course is not a Git repository, ...)."""


def worktree_base() -> Path:
    if os.environ.get(WORKTREES_ENV):
        return Path(os.environ[WORKTREES_ENV]).resolve()
    local = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CACHE_HOME")
    base = Path(local) if local else Path.home() / ".cache"
    return (base / "course-kit" / "worktrees").resolve()


def git(cwd: Path, *args: str, check: bool = True) -> str:
    proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True, stdin=subprocess.DEVNULL)
    if check and proc.returncode != 0:
        message = proc.stderr.decode("utf-8", errors="replace").strip()
        raise WorkspaceError(f"git {' '.join(args)} failed: {message}")
    return proc.stdout.decode("utf-8", errors="replace")


def tracked_files(folder: Path) -> list[str]:
    """Tracked and untracked, not ignored files (``/`` separators); every file when not a Git folder."""
    if (folder / ".git").exists():
        out = git(folder, "ls-files", "-co", "--exclude-standard", "-z")
        return sorted({p for p in out.split("\0") if p and (folder / p).is_file()})
    skip = {".git", ".venv", "build", "__pycache__", ".pytest_cache", ".ruff_cache"}
    found = []
    for directory, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in skip]
        found += [(Path(directory) / f).relative_to(folder).as_posix() for f in files]
    return sorted(found)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def snapshot(folder: Path) -> dict[str, str]:
    return {p: sha256(folder / p) for p in tracked_files(folder)}


@dataclass(frozen=True)
class Workspace:
    root: Path  # the course
    path: Path  # the worktree
    job_id: str
    base_commit: str
    base: dict  # the course's files (path -> SHA-256) when the workspace was made


def check_repository(root: Path) -> str:
    """Why no workspace can be made for ``root`` (empty: it can)."""
    if not (root / ".git").exists():
        return f"{root} is not the top folder of a Git repository (agent changes are prepared in a Git worktree)"
    if subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=root, capture_output=True).returncode != 0:
        return f"{root} has no commit yet"
    return ""


def _folder(root: Path, job_id: str) -> Path:
    tag = hashlib.sha256(str(root).lower().encode()).hexdigest()[:8]
    return worktree_base() / f"{root.name}-{tag}" / job_id


def create_workspace(root: Path, job_id: str) -> Workspace:
    problem = check_repository(root)
    if problem:
        raise WorkspaceError(problem)
    path = _folder(root, job_id)
    if path.exists():
        raise WorkspaceError(f"{path} already exists")
    path.parent.mkdir(parents=True, exist_ok=True)
    base_commit = git(root, "rev-parse", "HEAD").strip()
    git(root, "worktree", "add", "--detach", str(path), base_commit)
    base = snapshot(root)
    mirrored = snapshot(path)
    for rel, digest in base.items():
        if mirrored.get(rel) != digest:
            (path / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / rel, path / rel)
    for rel in set(mirrored) - set(base):
        (path / rel).unlink()
    return Workspace(root, path, job_id, base_commit, base)


def remove_workspace(root: Path, path: Path) -> None:
    """Remove a worktree made by :func:`create_workspace` (only paths under the worktree folder)."""
    path = Path(path).resolve()
    if not path.is_relative_to(worktree_base()) or path == worktree_base():
        raise WorkspaceError(f"{path} is not a course-kit worktree")
    if path.exists():
        git(root, "worktree", "remove", "--force", str(path), check=False)
        shutil.rmtree(path, ignore_errors=True)
    git(root, "worktree", "prune", check=False)


@contextlib.contextmanager
def agent_environment(root: Path, path: Path):
    """Environment for commands in the worktree: the course's ``.venv`` used as is (no sync, frozen lock)
    and the worktree's ``src`` first on the import path. Restored afterwards."""
    values = {
        "UV_PROJECT_ENVIRONMENT": str(root / ".venv"),
        "UV_NO_SYNC": "1",
        "UV_FROZEN": "1",
        "PYTHONPATH": os.pathsep.join(p for p in (str(path / "src"), os.environ.get("PYTHONPATH", "")) if p),
        "COURSE_ROOT": str(path),
    }
    saved = {k: os.environ.get(k) for k in (*values, "VIRTUAL_ENV")}
    os.environ.update(values)
    os.environ.pop("VIRTUAL_ENV", None)
    try:
        yield values
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
