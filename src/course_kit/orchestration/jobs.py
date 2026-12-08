"""Jobs: an approved plan run by a detached worker, recorded under ``build/studio/jobs/<job_id>/``.

Files of a job: ``plan.json`` (the approved plan), ``job.json`` (status, steps, worker), ``steps/*.log``
(output of each step), ``worker.log`` and, on request, ``cancel``. A plan that writes anything takes
``build/studio/active.lock``, so one writing job runs per course at a time. Nothing here runs on
import; the worker is started only by :func:`submit_job` and :func:`resume_job`.
"""

from __future__ import annotations

import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from course_kit.authoring.project import course_root
from course_kit.orchestration import _proc
from course_kit.orchestration.model import (
    ACTIVE,
    CANCELLED,
    INTERRUPTED,
    JOB_FORMAT,
    PENDING,
    QUEUED,
    RESUMABLE,
    RUNNING,
    STALE,
    SUCCEEDED,
    ApprovalError,
    ExecutionPlan,
    Job,
    JobError,
    StepRecord,
)
from course_kit.orchestration.plans import basis_changes, check_plan, content_basis

Root = str | os.PathLike
STUDIO_DIR = Path("build") / "studio"
JOBS_DIR = STUDIO_DIR / "jobs"
LOCK_FILE = STUDIO_DIR / "active.lock"
# A queued job whose worker never reported is considered interrupted after this delay.
START_GRACE_S = 120


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def write_json(path: Path, data: dict) -> None:
    """Write ``data`` atomically (temporary file in the same folder, then replace)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        for attempt in range(20):  # a reader may hold the file open for a moment on Windows
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if attempt == 19:
                    raise
                time.sleep(0.05)
    finally:
        Path(tmp).unlink(missing_ok=True)


def read_json(path: Path) -> dict:
    for attempt in range(20):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (PermissionError, ValueError):
            if attempt == 19:
                raise
            time.sleep(0.05)
    raise AssertionError("unreachable")


def job_dir(root: Path, job_id: str) -> Path:
    if not job_id or any(c in job_id for c in "/\\:") or job_id in (".", ".."):
        raise JobError(f"invalid job id {job_id!r}")
    return root / JOBS_DIR / job_id


# --------------------------------------------------------------------------- lock


def _lock_owner(root: Path) -> str | None:
    path = root / LOCK_FILE
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("job_id")
    except (OSError, ValueError):
        return None


def acquire_lock(root: Path, job_id: str) -> None:
    path = root / LOCK_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(2):
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            owner = _lock_owner(root)
            if owner and owner != job_id:
                try:
                    active = job_status(root, owner).active
                except JobError:
                    active = False
                if active:
                    raise JobError(f"job {owner} is running on this course; wait for it or cancel it") from None
            path.unlink(missing_ok=True)  # a lock left by a finished or vanished job
            continue
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"job_id": job_id, "pid": os.getpid(), "created": now()}, f)
        return
    raise JobError("could not take the course's job lock")


def release_lock(root: Path, job_id: str) -> None:
    if _lock_owner(root) == job_id:
        (root / LOCK_FILE).unlink(missing_ok=True)


# --------------------------------------------------------------------------- launching


def default_launcher(folder: Path) -> int:
    """Start the worker detached from this process; returns its PID."""
    log = (folder / "worker.log").open("a", encoding="utf-8")
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    env.pop("COURSE_ROOT", None)
    proc = subprocess.Popen(
        [sys.executable, "-m", "course_kit.orchestration.worker", str(folder)],
        cwd=folder,
        stdout=log,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        env=env,
        **_proc.detached_flags(),
    )
    log.close()
    return proc.pid


Launcher = Callable[[Path], int | None]


def _new_job_id() -> str:
    return f"{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(3)}"


def submit_job(root: Root, plan: ExecutionPlan, *, approve: str, launcher: Launcher | None = None) -> Job:
    """Start an approved plan. ``approve`` must equal ``plan.digest``; the plan must still match the
    course (:func:`check_plan`). :class:`ApprovalError` otherwise; :class:`JobError` when another
    writing job is active. Returns the job right after the worker was launched."""
    root = course_root(root)
    if approve != plan.digest:
        raise ApprovalError("the approval does not match the plan's digest")
    problems = check_plan(root, plan)
    if problems:
        raise ApprovalError("; ".join(problems))
    for job in list_jobs(root):
        if job.active and job.plan_digest == plan.digest:
            raise JobError(f"this plan is already running as job {job.job_id}")
    job_id = _new_job_id()
    folder = job_dir(root, job_id)
    writes = not plan.read_only
    if writes:
        acquire_lock(root, job_id)
    try:
        (folder / "steps").mkdir(parents=True)
        write_json(folder / "plan.json", plan.to_dict())
        data = {
            "format": JOB_FORMAT,
            "job_id": job_id,
            "root": str(root),
            "title": plan.title,
            "plan_digest": plan.digest,
            "status": QUEUED,
            "created": now(),
            "started": "",
            "finished": "",
            "heartbeat": "",
            "worker_pid": None,
            "worker_token": None,
            "child_pid": None,
            "child_token": None,
            "writes": writes,
            "basis": plan.basis,
            "error": "",
            "steps": [{"step_id": s.step_id, "status": PENDING} for s in plan.steps],
        }
        write_json(folder / "job.json", data)
        _launch(folder, launcher)
    except BaseException:
        release_lock(root, job_id)
        raise
    return job_status(root, job_id)


def _launch(folder: Path, launcher: Launcher | None) -> None:
    pid = (launcher or default_launcher)(folder)
    if pid:
        data = read_json(folder / "job.json")
        if data["status"] == QUEUED and not data.get("worker_pid"):
            data["worker_pid"], data["worker_token"] = pid, _proc.start_token(pid)
            write_json(folder / "job.json", data)


# --------------------------------------------------------------------------- reading


def _effective_status(data: dict) -> str:
    status = data["status"]
    if status not in ACTIVE:
        return status
    pid = data.get("worker_pid")
    if pid:
        return status if _proc.alive(pid, data.get("worker_token")) else INTERRUPTED
    created = datetime.fromisoformat(data["created"])
    return INTERRUPTED if (datetime.now() - created).total_seconds() > START_GRACE_S else status


def _job(root: Path, folder: Path, data: dict) -> Job:
    steps = tuple(
        StepRecord(**{k: v for k, v in s.items() if k in StepRecord.__dataclass_fields__}) for s in data["steps"]
    )
    return Job(
        job_id=data["job_id"],
        root=root,
        folder=folder,
        title=data["title"],
        plan_digest=data["plan_digest"],
        status=_effective_status(data),
        created=data["created"],
        started=data.get("started", ""),
        finished=data.get("finished", ""),
        heartbeat=data.get("heartbeat", ""),
        steps=steps,
        error=data.get("error", ""),
        worker_pid=data.get("worker_pid"),
    )


def job_status(root: Root, job_id: str) -> Job:
    root = course_root(root)
    folder = job_dir(root, job_id)
    if not (folder / "job.json").is_file():
        raise JobError(f"no job {job_id!r} in {root}")
    return _job(root, folder, read_json(folder / "job.json"))


def job_plan(root: Root, job_id: str) -> ExecutionPlan:
    root = course_root(root)
    return ExecutionPlan.from_dict(read_json(job_dir(root, job_id) / "plan.json"))


def list_jobs(root: Root) -> list[Job]:
    """Jobs of the course, newest first (folders without a readable ``job.json`` are skipped)."""
    root = course_root(root)
    folder = root / JOBS_DIR
    jobs = []
    if folder.is_dir():
        for sub in sorted(folder.iterdir(), reverse=True):
            try:
                jobs.append(_job(root, sub, read_json(sub / "job.json")))
            except (OSError, ValueError, KeyError, TypeError):
                continue
    return jobs


def active_job(root: Root) -> Job | None:
    return next((j for j in list_jobs(root) if j.active), None)


def read_log(root: Root, job_id: str, step_id: str | None = None, offset: int = 0) -> tuple[str, int]:
    """Text of a step's log (or of the worker log) from byte ``offset``; returns the text and the new offset."""
    folder = job_dir(course_root(root), job_id)
    path = folder / "worker.log" if step_id is None else folder / "steps" / f"{step_id}.log"
    if not path.is_file():
        return "", offset
    with path.open("rb") as f:
        f.seek(offset)
        data = f.read()
    return data.decode("utf-8", errors="replace"), offset + len(data)


# --------------------------------------------------------------------------- control


def _mark_stopped(root: Path, folder: Path, status: str, message: str) -> None:
    data = read_json(folder / "job.json")
    for step in data["steps"]:
        if step["status"] in (PENDING, RUNNING):
            step["status"] = status
    data.update(status=status, finished=now(), error=message)
    write_json(folder / "job.json", data)
    release_lock(root, data["job_id"])


def cancel_job(root: Root, job_id: str, *, wait_s: float = 5.0) -> Job:
    """Ask the worker to stop; if it has not stopped after ``wait_s``, kill its process tree. Steps
    that did not finish are marked cancelled. A finished job is returned unchanged."""
    root = course_root(root)
    folder = job_dir(root, job_id)
    job = job_status(root, job_id)
    if job.status not in ACTIVE:
        if job.status == INTERRUPTED and read_json(folder / "job.json")["status"] in ACTIVE:
            _mark_stopped(root, folder, CANCELLED, "cancelled after the worker had stopped")
            return job_status(root, job_id)
        return job
    (folder / "cancel").write_text(now(), encoding="utf-8")
    deadline = time.monotonic() + wait_s
    while time.monotonic() < deadline:
        if job_status(root, job_id).status not in ACTIVE:
            break
        time.sleep(0.2)
    data = read_json(folder / "job.json")
    if data["status"] in ACTIVE:
        _proc.kill_tree(data.get("child_pid"), data.get("child_token"))
        _proc.kill_tree(data.get("worker_pid"), data.get("worker_token"))
        _mark_stopped(root, folder, CANCELLED, "cancelled (worker stopped)")
    return job_status(root, job_id)


def resume_job(root: Root, job_id: str, *, approve: str, launcher: Launcher | None = None) -> Job:
    """Run the steps of a failed, interrupted or cancelled job that did not succeed, under the same
    approval (``approve`` = the plan's digest). When the course changed since the last finished step
    (anything but the job's own results), the job is marked ``stale`` and :class:`ApprovalError` is
    raised: plan again."""
    root = course_root(root)
    folder = job_dir(root, job_id)
    job = job_status(root, job_id)
    if job.status not in RESUMABLE:
        raise JobError(f"job {job_id} is {job.status}; only {', '.join(RESUMABLE)} jobs can resume")
    plan = job_plan(root, job_id)
    if approve != plan.digest or plan.compute_digest() != plan.digest:
        raise ApprovalError("the approval does not match the job's plan")
    data = read_json(folder / "job.json")
    changes = basis_changes(data["basis"], content_basis(root))
    if changes:
        data.update(status=STALE, error="the course changed since the job ran: " + "; ".join(changes))
        write_json(folder / "job.json", data)
        raise ApprovalError(data["error"] + "; plan again")
    if data.get("writes"):
        acquire_lock(root, job_id)
    (folder / "cancel").unlink(missing_ok=True)
    for step in data["steps"]:
        if step["status"] != SUCCEEDED:
            step.update(status=PENDING, message="")
    data.update(status=QUEUED, created=now(), finished="", error="", worker_pid=None, worker_token=None)
    write_json(folder / "job.json", data)
    try:
        _launch(folder, launcher)
    except BaseException:
        release_lock(root, job_id)
        raise
    return job_status(root, job_id)


def wait_job(root: Root, job_id: str, *, timeout_s: float | None = None, poll_s: float = 0.5) -> Job:
    deadline = None if timeout_s is None else time.monotonic() + timeout_s
    while True:
        job = job_status(root, job_id)
        if not job.active or (deadline is not None and time.monotonic() > deadline):
            return job
        time.sleep(poll_s)


def prune_jobs(root: Root, keep: int = 50) -> list[str]:
    """Remove the folders of finished jobs beyond the ``keep`` newest; returns the removed ids."""
    removed = []
    for job in list_jobs(root)[keep:]:
        if not job.active:
            shutil.rmtree(job.folder, ignore_errors=True)
            removed.append(job.job_id)
    return removed


__all__ = [
    "JOBS_DIR",
    "LOCK_FILE",
    "STUDIO_DIR",
    "active_job",
    "cancel_job",
    "job_plan",
    "job_status",
    "list_jobs",
    "prune_jobs",
    "read_log",
    "resume_job",
    "submit_job",
    "wait_job",
]
