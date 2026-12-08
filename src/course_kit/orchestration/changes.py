"""Change sets: what an agent changed in its worktree, checked, reviewed, then applied to the course.

:func:`collect_changes` compares the worktree with the course's files at the time the workspace was
made (ignored files, such as ``build/``, never count). A change set is approvable only when every
changed path is inside the operation's scope and outside the protected paths, nothing was written
outside the worktree (the course and the engine checkout are hashed before and after the agent), no
validation problem is introduced and the checks pass. :func:`apply_changeset` needs the change set's
digest; it rejects conflicts before writing, replaces every file through a temporary file, and puts
the replaced files back if a replacement fails. The course's Git history is never touched.
"""

from __future__ import annotations

import difflib
import fnmatch
import hashlib
import json
import os
import tempfile
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

from course_kit.authoring.model import Diagnostic, ProposalRejected, StaleProposalError
from course_kit.orchestration.workspace import Workspace, sha256, snapshot

# Never changed by an agent proposal: dependencies, history, instructions, sources and packaged media.
PROTECTED = (
    ".git/*",
    ".github/*",
    ".venv/*",
    "pyproject.toml",
    "uv.lock",
    ".copier-answers.yml",
    ".gitignore",
    "assets/*",
    "sources/*",
)
MAX_DIFF_CHARS = 200_000


class ChangeSetWriteError(OSError):
    """Applying failed while replacing files; ``rolled_back`` says whether every replaced file was restored."""

    written = False

    def __init__(self, message: str, rolled_back: bool):
        super().__init__(message)
        self.rolled_back = rolled_back


@dataclass(frozen=True)
class FileChange:
    path: str
    op: str  # added | modified | deleted
    base_sha256: str | None
    after_sha256: str | None
    diff: str = ""
    binary: bool = False
    size: int = 0


@dataclass(frozen=True)
class ChangeSet:
    root: Path
    job_id: str
    workspace: Path
    base_commit: str
    files: tuple[FileChange, ...]
    introduced: tuple[Diagnostic, ...] = ()
    resolved: tuple[Diagnostic, ...] = ()
    preexisting: tuple[Diagnostic, ...] = ()
    checks: tuple[str, ...] = ()  # problem reports of the checks (empty: passed)
    blocked_paths: tuple[str, ...] = ()
    guard_problems: tuple[str, ...] = ()
    summary: str = ""
    digest: str = ""
    notes: tuple[str, ...] = field(default_factory=tuple)

    @property
    def approvable(self) -> bool:
        return bool(self.files) and not (self.blocked_paths or self.guard_problems or self.introduced or self.checks)

    def problems(self) -> list[str]:
        found = []
        if not self.files:
            found.append("the agent changed no file")
        found += [f"outside the allowed scope or protected: {p}" for p in self.blocked_paths]
        found += list(self.guard_problems)
        found += [f"introduces: {d.message}" for d in self.introduced]
        found += [f"checks failed:\n{c}" for c in self.checks]
        return found

    def to_dict(self) -> dict:
        data = asdict(self)
        for key in ("root", "workspace"):
            data[key] = str(data[key])
        return data

    @classmethod
    def from_dict(cls, data: dict) -> ChangeSet:
        diag = lambda items: tuple(Diagnostic(**d) for d in items)  # noqa: E731
        return cls(
            root=Path(data["root"]),
            job_id=data["job_id"],
            workspace=Path(data["workspace"]),
            base_commit=data["base_commit"],
            files=tuple(FileChange(**f) for f in data["files"]),
            introduced=diag(data["introduced"]),
            resolved=diag(data["resolved"]),
            preexisting=diag(data["preexisting"]),
            checks=tuple(data["checks"]),
            blocked_paths=tuple(data["blocked_paths"]),
            guard_problems=tuple(data["guard_problems"]),
            summary=data["summary"],
            digest=data["digest"],
            notes=tuple(data.get("notes", ())),
        )


@dataclass(frozen=True)
class AppliedChangeSet:
    changeset: ChangeSet
    written: bool
    verified: bool
    problems: tuple[str, ...]
    previous: dict  # path -> previous bytes (None: the file did not exist)


def in_scope(path: str, scope: tuple[str, ...]) -> bool:
    return any(fnmatch.fnmatchcase(path, pattern) for pattern in scope)


def protected(path: str) -> bool:
    return in_scope(path, PROTECTED)


def _diff(root: Path, ws: Path, change: FileChange) -> tuple[str, bool, int]:
    before = (root / change.path).read_bytes() if change.base_sha256 else b""
    after = (ws / change.path).read_bytes() if change.after_sha256 else b""
    try:
        a, b = before.decode("utf-8"), after.decode("utf-8")
    except UnicodeDecodeError:
        return f"binary file, {len(before)} -> {len(after)} bytes", True, len(after)
    text = "".join(
        difflib.unified_diff(
            a.splitlines(keepends=True),
            b.splitlines(keepends=True),
            f"a/{change.path}" if change.base_sha256 else "/dev/null",
            f"b/{change.path}" if change.after_sha256 else "/dev/null",
        )
    )
    if len(text) > MAX_DIFF_CHARS:
        text = text[:MAX_DIFF_CHARS] + "\n... (diff shortened)\n"
    return text, False, len(after)


def _digest(root: Path, job_id: str, files: tuple[FileChange, ...]) -> str:
    payload = {
        "operation": "apply_changeset",
        "root": str(root),
        "job_id": job_id,
        "files": sorted((f.path, f.op, f.base_sha256, f.after_sha256) for f in files),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def _subtract(a, b) -> tuple:
    left, out = Counter(b), []
    for d in a:
        if left[d]:
            left[d] -= 1
        else:
            out.append(d)
    return tuple(out)


def collect_changes(
    ws: Workspace,
    *,
    scope: tuple[str, ...],
    checks: tuple[str, ...] = (),
    guard_problems: tuple[str, ...] = (),
    summary: str = "",
    notes: tuple[str, ...] = (),
) -> ChangeSet:
    """The worktree's changes against the course as it was when the workspace was made."""
    from course_kit.authoring import validate_project

    after = snapshot(ws.path)
    files = []
    for rel in sorted(set(ws.base) | set(after)):
        b, a = ws.base.get(rel), after.get(rel)
        if b == a:
            continue
        op = "added" if b is None else "deleted" if a is None else "modified"
        change = FileChange(rel, op, b, a)
        diff, binary, size = _diff(ws.root, ws.path, change)
        files.append(FileChange(rel, op, b, a, diff, binary, size))
    files = tuple(files)
    blocked = tuple(f.path for f in files if protected(f.path) or not in_scope(f.path, scope))
    introduced = resolved = preexisting = ()
    if files:
        now = list(validate_project(ws.root).diagnostics)
        proposed = list(validate_project(ws.path).diagnostics)
        introduced, resolved = _subtract(proposed, now), _subtract(now, proposed)
        preexisting = tuple(d for d in proposed if d in now)
    return ChangeSet(
        ws.root, ws.job_id, ws.path, ws.base_commit, files, introduced, resolved, preexisting, tuple(checks),
        blocked, tuple(guard_problems), summary, _digest(ws.root, ws.job_id, files), tuple(notes),
    )  # fmt: skip


# --------------------------------------------------------------------------- apply


def _current(path: Path) -> str | None:
    return sha256(path) if path.is_file() else None


def apply_changeset(root: Path, cs: ChangeSet, *, approve: str) -> AppliedChangeSet:
    """Write an approved change set into the course. :class:`ProposalRejected` (nothing written) for a
    wrong approval or a change set that is not approvable; :class:`StaleProposalError` (nothing written)
    when a course file or a worktree file changed since the review; :class:`ChangeSetWriteError` when a
    replacement fails (the files replaced so far are restored). After success this never raises."""
    from course_kit.registry import cache_clear

    root = Path(root).resolve()
    if root != Path(cs.root):
        raise ProposalRejected(f"the change set is for {cs.root}, not {root}")
    if approve != cs.digest or _digest(Path(cs.root), cs.job_id, cs.files) != cs.digest:
        raise ProposalRejected("the approval does not match this change set")
    if not cs.approvable:
        raise ProposalRejected("the change set cannot be applied: " + "; ".join(cs.problems()))
    conflicts = []
    for f in cs.files:
        if _current(root / f.path) != f.base_sha256:
            conflicts.append(f"{f.path} changed in the course since the review")
        if _current(Path(cs.workspace) / f.path) != f.after_sha256:
            conflicts.append(f"{f.path} changed in the agent's worktree since the review")
    if conflicts:
        raise StaleProposalError("; ".join(conflicts))

    previous = {f.path: (root / f.path).read_bytes() if f.base_sha256 else None for f in cs.files}
    staged: list[tuple[FileChange, Path | None]] = []
    try:
        for f in cs.files:
            if f.after_sha256 is None:
                staged.append((f, None))
                continue
            target = root / f.path
            target.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".tmp")
            with os.fdopen(fd, "wb") as out:
                out.write((Path(cs.workspace) / f.path).read_bytes())
                out.flush()
                os.fsync(out.fileno())
            staged.append((f, Path(tmp)))
    except OSError as exc:
        for _, tmp in staged:
            if tmp:
                tmp.unlink(missing_ok=True)
        raise ChangeSetWriteError(f"could not prepare the files: {exc}", rolled_back=True) from exc

    done: list[str] = []
    try:
        for f, tmp in [s for s in staged if s[1]] + [s for s in staged if not s[1]]:
            target = root / f.path
            if tmp is None:
                target.unlink()
            else:
                os.replace(tmp, target)
            done.append(f.path)
    except OSError as exc:
        rolled_back = True
        for rel in done:
            try:
                if previous[rel] is None:
                    (root / rel).unlink(missing_ok=True)
                else:
                    (root / rel).write_bytes(previous[rel])
            except OSError:
                rolled_back = False
        for _, tmp in staged:
            if tmp:
                tmp.unlink(missing_ok=True)
        raise ChangeSetWriteError(f"replacing the files failed ({exc})", rolled_back) from exc

    problems = []
    try:
        cache_clear()
        for f in cs.files:
            if _current(root / f.path) != f.after_sha256:
                problems.append(f"{f.path} does not have the approved content after the write")
    except Exception as exc:  # written: report, never raise
        problems.append(f"verification failed ({type(exc).__name__}: {exc})")
    return AppliedChangeSet(cs, True, not problems, tuple(problems), previous)


def save_changeset(folder: Path, cs: ChangeSet) -> Path:
    from course_kit.orchestration.jobs import write_json

    path = folder / "changeset.json"
    write_json(path, cs.to_dict())
    return path


def load_changeset(folder: Path) -> ChangeSet | None:
    path = Path(folder) / "changeset.json"
    if not path.is_file():
        return None
    return ChangeSet.from_dict(json.loads(path.read_text(encoding="utf-8")))
