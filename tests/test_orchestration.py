"""Plans, approvals, jobs and the worker (course_kit.orchestration) on fixture copies; no uv, no media."""

from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
from test_authoring import _course, _media, _tree

from course_kit import cli
from course_kit.orchestration import (
    ApprovalError,
    JobError,
    PlanError,
    cancel_job,
    check_plan,
    job_status,
    list_jobs,
    plan_tools,
    read_log,
    resume_job,
    submit_job,
    wait_job,
    worker,
)
from course_kit.orchestration import commands as commands_module


def inline(folder: Path):
    """Run the worker in this process, to the end."""
    worker.run_job(folder)


def threaded(folder: Path) -> int:
    threading.Thread(target=worker.run_job, args=(folder,), daemon=True).start()
    return None


def _fake_commands(monkeypatch, code: str = "", exit_code: int = 0):
    """Replace every planned command by a Python snippet (``code``) exiting with ``exit_code``."""

    def command_for(root, tool, arguments):
        script = f"import sys, time\nprint('fake {tool}', flush=True)\n{code}\nsys.exit({exit_code})"
        return [sys.executable, "-c", script], root, None

    monkeypatch.setattr(commands_module, "command_for", command_for)


def _scripts(root: Path) -> list[Path]:
    return sorted((root / "content" / "demo" / "narration").glob("*_script.md"))


def test_plans_validate_arguments_split_chapters_and_derive_approvals(tmp_path):
    root = _course(tmp_path)
    tree = _tree(root)
    plan = plan_tools(root, [("render_chapters", {"part": "demo", "quality": "final"}), ("validate", {})])
    assert [s.step_id for s in plan.steps] == [
        "01-render_chapters-demo-D01",
        "01-render_chapters-demo-D02",
        "02-validate",
    ]
    assert plan.steps[0].arguments == {"part": "demo", "chapters": ["D01"], "quality": "final"}
    assert plan.approvals == ("write_files", "replace_media", "run_course_code", "run_programs")
    assert plan.steps[2].approvals == () and not plan.read_only
    assert plan_tools(root, [("validate", {})]).read_only
    generate = plan_tools(
        root, [("narration_generate", {"chapters": ["D01"], "cues": ["c02"], "overwrite_recordings": True})]
    )
    assert "destructive" in generate.approvals and generate.steps[0].arguments["part"] == "demo"
    assert _tree(root) == tree  # planning writes nothing

    with pytest.raises(PlanError, match="is not a part of this course"):
        plan_tools(root, [("render_chapters", {"part": "nope"})])
    with pytest.raises(PlanError, match="no tool"):
        plan_tools(root, [("teleport", {})])
    with pytest.raises(PlanError, match="not available through plans"):
        plan_tools(root, [("narration_preview", {})])
    with pytest.raises(PlanError, match="cues need exactly one chapter"):
        plan_tools(root, [("narration_generate", {"cues": ["c01"]})])


def test_digest_covers_arguments_and_content(tmp_path):
    root = _course(tmp_path)
    a = plan_tools(root, [("write_scripts", {"part": "demo"})])
    assert a.digest == plan_tools(root, [("write_scripts", {"part": "demo"})]).digest
    assert a.digest != plan_tools(root, [("write_scripts", {})]).digest
    assert check_plan(root, a) == []
    narration = root / "content" / "demo" / "narration" / "D01.json"
    narration.write_text(narration.read_text(encoding="utf-8").replace("Welcome", "Hello"), encoding="utf-8")
    assert check_plan(root, a) == [
        "the course changed since the plan was built (changed: content/demo/narration/D01.json)"
    ]
    with pytest.raises(ApprovalError, match="changed since the plan"):
        submit_job(root, a, approve=a.digest, launcher=inline)
    fresh = plan_tools(root, [("write_scripts", {"part": "demo"})])
    with pytest.raises(ApprovalError, match="does not match"):
        submit_job(root, fresh, approve="0" * 64, launcher=inline)
    tampered = fresh.__class__(**{**fresh.__dict__, "title": "other"})
    assert check_plan(root, tampered) == ["the plan does not match its digest (it was modified after it was built)"]
    assert list_jobs(root) == []


def test_job_runs_the_real_command_and_checks_the_result(tmp_path):
    root = _course(tmp_path)
    for path in _scripts(root):
        path.unlink()
    plan = plan_tools(root, [("write_scripts", {"part": "demo"}), ("narration_status", {})])

    job = submit_job(root, plan, approve=plan.digest, launcher=inline)

    job = job_status(root, job.job_id)
    assert job.status == "succeeded" and [s.status for s in job.steps] == ["succeeded", "succeeded"]
    assert len(_scripts(root)) == 2
    log = read_log(root, job.job_id, job.steps[0].step_id)[0]
    assert "-m course_kit.cli scripts --part demo" in log and "D01_script.md" in log
    assert "totals: missing 4" in read_log(root, job.job_id, job.steps[1].step_id)[0]
    assert not (root / "build" / "studio" / "active.lock").exists()
    assert cli.main(["jobs", "list", "--course", str(root)]) == 0


def test_failures_stop_the_job_and_resume_skips_finished_steps(tmp_path, monkeypatch):
    root = _course(tmp_path)
    _media(root)
    plan = plan_tools(root, [("write_scripts", {"part": "demo"}), ("render_chapters", {"part": "demo"})])
    _fake_commands(monkeypatch, exit_code=1)
    job = submit_job(root, plan, approve=plan.digest, launcher=inline)
    job = job_status(root, job.job_id)
    assert job.status == "failed" and [s.status for s in job.steps] == ["failed", "pending", "pending"]
    assert job.steps[0].message == "the command exited 1"

    # exit 0 but no current result: the postcondition fails the step
    _fake_commands(monkeypatch)
    for path in _scripts(root):
        path.write_text("outdated", encoding="utf-8")
    with pytest.raises(ApprovalError):
        resume_job(root, job.job_id, approve="0" * 64)
    resume_job(root, job.job_id, approve=plan.digest, launcher=inline)
    job = job_status(root, job.job_id)
    assert job.status == "failed" and "is stale" in job.steps[0].message

    # now the scripts are current; the fake render succeeds and the timing (from _media) is current for D01 only
    monkeypatch.setattr(commands_module, "command_for", lambda r, t, a: ([sys.executable, "-c", "pass"], r, None))
    from course_kit.authoring.project import read_course, read_part
    from course_kit.scripts_md import chapter_script

    for ch in read_part(root, read_course(root), "demo").chapters:
        ch.transcript_path.write_text(chapter_script(ch), encoding="utf-8", newline="\n")
    resume_job(root, job.job_id, approve=plan.digest, launcher=inline)
    job = job_status(root, job.job_id)
    assert [s.status for s in job.steps] == ["succeeded", "succeeded", "failed"]
    assert "D02_timing.json is missing" in job.steps[2].message

    # an edit by someone else makes the job stale: it cannot resume under the old approval
    lesson = root / "content" / "demo" / "lesson.json"
    lesson.write_text(lesson.read_text(encoding="utf-8").replace("Second Chapter", "Chapter Two"), encoding="utf-8")
    with pytest.raises(ApprovalError, match="changed since the job ran"):
        resume_job(root, job.job_id, approve=plan.digest, launcher=inline)
    assert job_status(root, job.job_id).status == "stale"


def test_timeouts_and_cancellation_kill_the_command(tmp_path, monkeypatch):
    root = _course(tmp_path)
    from course_kit.orchestration import Limits

    _fake_commands(monkeypatch, code="time.sleep(30)")
    quick = plan_tools(root, [("write_scripts", {"part": "demo"})], limits=Limits(step_timeout_s=1))
    job = submit_job(root, quick, approve=quick.digest, launcher=inline)
    assert job_status(root, job.job_id).steps[0].exit_code == 124

    plan = plan_tools(root, [("write_scripts", {"part": "demo"}), ("render_chapters", {"part": "demo"})])
    job = submit_job(root, plan, approve=plan.digest, launcher=threaded)
    deadline = time.monotonic() + 10
    while job_status(root, job.job_id).steps[0].status != "running" and time.monotonic() < deadline:
        time.sleep(0.1)
    data = json.loads((job.folder / "job.json").read_text(encoding="utf-8"))
    other = plan_tools(root, [("write_scripts", {})])
    with pytest.raises(JobError, match="is running on this course"):
        submit_job(root, other, approve=other.digest, launcher=inline)
    t0 = time.monotonic()
    job = cancel_job(root, job.job_id)
    assert time.monotonic() - t0 < 10 and job.status == "cancelled"
    assert [s.status for s in job.steps] == ["cancelled", "cancelled", "cancelled"]
    from course_kit.orchestration import _proc

    child = data.get("child_pid")
    assert child and not _proc.alive(child)
    assert not (root / "build" / "studio" / "active.lock").exists()


def test_a_dead_worker_reads_as_interrupted_and_a_stale_lock_is_taken_over(tmp_path, monkeypatch):
    root = _course(tmp_path)
    _fake_commands(monkeypatch)
    plan = plan_tools(root, [("write_scripts", {"part": "demo"})])
    dead = subprocess.Popen([sys.executable, "-c", "pass"])
    dead.wait()
    job = submit_job(root, plan, approve=plan.digest, launcher=lambda folder: dead.pid)
    assert job_status(root, job.job_id).status == "interrupted"
    assert (root / "build" / "studio" / "active.lock").exists()  # left behind by the dead worker

    other = plan_tools(root, [("write_scripts", {})])
    second = submit_job(root, other, approve=other.digest, launcher=inline)  # the stale lock is taken over
    assert job_status(root, second.job_id).status in ("succeeded", "failed")
    resumed = resume_job(root, job.job_id, approve=plan.digest, launcher=inline)
    assert job_status(root, resumed.job_id).steps[0].status in ("succeeded", "failed")


def test_tools_command_plans_then_runs_an_approved_tool_in_a_detached_worker(tmp_path, monkeypatch, capsys):
    root = _course(tmp_path)
    for path in _scripts(root):
        path.unlink()
    monkeypatch.setenv("COURSE_ROOT", str(root))
    assert cli.main(["tools", "run", "write_scripts", "--arg", "part=demo"]) == 3
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "plan: write_scripts (1 step(s))" and "write_content" in lines[3]
    digest = lines[-2].removeprefix("digest: ")
    assert _scripts(root) == []

    assert cli.main(["tools", "run", "write_scripts", "--arg", "part=demo", "--approve", digest]) == 0
    out = capsys.readouterr().out
    assert "succeeded" in out and len(_scripts(root)) == 2
    job_id = list_jobs(root)[0].job_id
    assert wait_job(root, job_id, timeout_s=5).status == "succeeded"
    assert cli.main(["jobs", "show", job_id]) == 0 and job_id in capsys.readouterr().out
