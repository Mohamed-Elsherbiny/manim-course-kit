"""The job worker: runs the steps of an approved plan in order (``python -m course_kit.orchestration.worker DIR``).

Read-only catalog tools run in-process through :func:`course_kit.tools.invoke_tool`; the other tools run
as the course's own command (:mod:`course_kit.orchestration.commands`) with their output in the step's
log; operations (such as agent requests) run their registered function. After each command its
*postcondition* is checked with the read-only services (for example, a rendered chapter's timing
must be current): a command that exits 0 without producing a current artifact fails. The worker stops
at the first failure, honours the ``cancel`` file and the plan's time limits, and never raises.
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

from course_kit.orchestration import _proc
from course_kit.orchestration.jobs import now, read_json, release_lock, write_json
from course_kit.orchestration.model import (
    CANCELLED,
    FAILED,
    PENDING,
    RUNNING,
    SUCCEEDED,
    ExecutionPlan,
    PlanStep,
)
from course_kit.orchestration.plans import content_basis

HEARTBEAT_S = 2.0


class _Cancelled(Exception):
    pass


class _Job:
    """The job file, shared between the step loop and the heartbeat thread."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.path = folder / "job.json"
        self.lock = threading.Lock()
        self.data = read_json(self.path)

    def save(self, **changes) -> None:
        with self.lock:
            self.data.update(changes)
            write_json(self.path, self.data)

    def step(self, index: int, **changes) -> None:
        with self.lock:
            self.data["steps"][index].update(changes)
            write_json(self.path, self.data)

    def cancelled(self) -> bool:
        return (self.folder / "cancel").exists()


class StepContext:
    """What an operation receives: the course, its arguments, a log and cancellation."""

    def __init__(self, job: _Job, root: Path, plan: ExecutionPlan, step: PlanStep, log: Path):
        self.job, self.root, self.plan, self.step, self.log_path = job, root, plan, step, log
        self.arguments = dict(step.arguments)
        self.limits = plan.limits
        self.folder = job.folder
        self.job_id = job.data["job_id"]

    def log(self, text: str) -> None:
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(text.rstrip("\n") + "\n")

    def cancelled(self) -> bool:
        return self.job.cancelled()

    def run(self, argv: list[str], cwd: Path, env: dict | None = None, timeout_s: float | None = None) -> int:
        """Run a command with its output appended to the step log; cancellation and the timeout kill its tree."""
        return _run_command(self.job, argv, cwd, env, self.log_path, timeout_s or self.limits.step_timeout_s)


def _run_command(job: _Job, argv, cwd, env, log: Path, timeout_s: float) -> int:
    with log.open("a", encoding="utf-8") as out:
        out.write(f"$ {' '.join(argv)}\n")
        out.flush()
        try:
            proc = subprocess.Popen(
                argv, cwd=cwd, env=env, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                **_proc.group_flags(),
            )  # fmt: skip
        except FileNotFoundError as exc:
            out.write(f"cannot start: {exc}\n")
            return 127
        job.save(child_pid=proc.pid, child_token=_proc.start_token(proc.pid))
        t0 = time.monotonic()
        try:
            while proc.poll() is None:
                if job.cancelled():
                    _proc.kill_tree(proc.pid)
                    proc.wait()
                    raise _Cancelled()
                if time.monotonic() - t0 > timeout_s:
                    _proc.kill_tree(proc.pid)
                    proc.wait()
                    out.write(f"timed out after {timeout_s:.0f} s\n")
                    return 124
                time.sleep(0.2)
        finally:
            job.save(child_pid=None, child_token=None)
        return proc.returncode


# --------------------------------------------------------------------------- postconditions


def postcondition(root: Path, tool: str, arguments: dict) -> str:
    """Why the tool's expected result is not there (empty: it is)."""
    from course_kit.authoring import artifacts
    from course_kit.authoring.project import read_course, read_part

    if tool not in ("write_scripts", "narration_generate", "render_chapters", "package_videos"):
        return ""
    course = read_course(root)
    parts = [arguments["part"]] if arguments.get("part") else list(course.parts)
    settings, lexicon, problem = artifacts.narration_inputs(root)
    problems = []
    for part_id in parts:
        part = read_part(root, course, part_id)
        chapters = arguments.get("chapters") or part.chapter_ids()
        for ch in (part.chapter(c) for c in chapters):
            status = artifacts.chapter_artifacts(ch, settings, lexicon, problem)
            if tool == "write_scripts":
                checked = [status.script]
            elif tool == "narration_generate":
                cues = set(arguments.get("cues") or [a.cue for a in status.audio])
                checked = [a for a in status.audio if a.cue in cues and a.status != "recording"]
            elif tool == "render_chapters":
                checked = [status.timing]
            else:
                checked = [status.captions]
            problems += [
                f"{a.path.relative_to(root).as_posix()} is {a.status}" + (f" ({a.detail})" if a.detail else "")
                for a in checked
                if a.status != "current"
            ]
            if tool == "render_chapters" and status.video.status == "missing":
                problems.append(f"{status.video.path.relative_to(root).as_posix()} is missing")
    return "; ".join(problems)


# --------------------------------------------------------------------------- steps


def _run_step(
    job: _Job, root: Path, plan: ExecutionPlan, step: PlanStep, log: Path
) -> tuple[str, int | None, str, dict]:
    if step.kind == "operation":
        from course_kit.orchestration.operations import OPERATIONS

        result = OPERATIONS[step.tool].run(StepContext(job, root, plan, step, log)) or {}
        ok = result.get("ok", True)
        return (SUCCEEDED if ok else FAILED), (0 if ok else 1), result.get("message", ""), result
    from course_kit.tools import describe_tool, invoke_tool

    spec = describe_tool(step.tool, root)
    if spec.invocable:
        result = invoke_tool(root, step.tool, step.arguments)
        with log.open("a", encoding="utf-8") as f:
            f.write("\n".join(result.lines) + ("\n" if result.lines else ""))
            for d in result.diagnostics if result.status in ("error", "invalid_arguments") else ():
                f.write(d.message + "\n")
        status = SUCCEEDED if result.exit_code == 0 else FAILED
        message = "" if status == SUCCEEDED else f"{step.tool} exited {result.exit_code} ({result.status})"
        return status, result.exit_code, message, {"data": result.data}
    from course_kit.orchestration.commands import command_for

    argv, cwd, env = command_for(root, step.tool, step.arguments)
    code = _run_command(job, argv, cwd, env, log, plan.limits.step_timeout_s)
    if code != 0:
        return FAILED, code, f"the command exited {code}", {}
    problem = postcondition(root, step.tool, step.arguments)
    if problem:
        return FAILED, code, f"the command succeeded but the result is not current: {problem}", {}
    return SUCCEEDED, code, "", {}


def run_job(folder: Path) -> str:
    """Run the pending steps of the job in ``folder``; returns the final job status. Never raises."""
    folder = Path(folder)
    job = _Job(folder)
    root = Path(job.data["root"])
    stop = threading.Event()
    status = FAILED
    try:
        plan = ExecutionPlan.from_dict(read_json(folder / "plan.json"))
        job.save(
            status=RUNNING, started=now(), heartbeat=now(), worker_pid=os.getpid(),
            worker_token=_proc.start_token(os.getpid()),
        )  # fmt: skip

        def beat():
            while not stop.wait(HEARTBEAT_S):
                job.save(heartbeat=now())

        threading.Thread(target=beat, daemon=True).start()
        deadline = time.monotonic() + plan.limits.job_timeout_s
        status = SUCCEEDED
        for index, step in enumerate(plan.steps):
            if job.data["steps"][index]["status"] == SUCCEEDED:
                continue
            if job.cancelled():
                status = CANCELLED
                break
            if time.monotonic() > deadline:
                status = FAILED
                job.save(error=f"the job exceeded its time limit ({plan.limits.job_timeout_s:.0f} s)")
                break
            log = folder / "steps" / f"{step.step_id}.log"
            job.step(index, status=RUNNING, started=now(), log=log.relative_to(folder).as_posix(), message="")
            t0 = time.monotonic()
            try:
                result = _run_step(job, root, plan, step, log)
            except _Cancelled:
                result = (CANCELLED, None, "cancelled", {})
            except Exception as exc:  # recorded, never raised
                with log.open("a", encoding="utf-8") as f:
                    f.write(traceback.format_exc())
                result = (FAILED, None, f"{type(exc).__name__}: {exc}", {})
            step_status, code, message, data = result
            job.step(
                index, status=step_status, exit_code=code, finished=now(), duration_s=round(time.monotonic() - t0, 2),
                message=message, result=data,
            )  # fmt: skip
            if step_status != SUCCEEDED:
                status = step_status
                job.save(error=f"{step.step_id}: {message}")
                break
            job.save(basis=content_basis(root))
        if status == CANCELLED:
            for record in job.data["steps"]:
                if record["status"] in (PENDING, RUNNING):
                    record["status"] = CANCELLED
    except Exception as exc:
        status = FAILED
        job.save(error=f"worker error: {type(exc).__name__}: {exc}")
        traceback.print_exc()
    finally:
        stop.set()
        job.save(status=status, finished=now(), heartbeat=now())
        release_lock(root, job.data["job_id"])
    return status


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    return 0 if run_job(Path(args[0])) == SUCCEEDED else 1


if __name__ == "__main__":
    raise SystemExit(main())
