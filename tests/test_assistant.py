"""Agent worktrees, change sets and assistant operations, with a scripted agent (never Copilot)."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest
from test_authoring import FIXTURE, _tree
from test_factory import OUTLINE, FakeMedia
from test_factory import _script as factory_script

from course_kit.authoring import ProposalRejected, StaleProposalError, preview_cue_text
from course_kit.factory.agent import ScriptedAgent
from course_kit.orchestration import (
    PlanError,
    assistant,
    changes,
    job_status,
    plan_operation,
    submit_job,
    worker,
)
from course_kit.orchestration.assistant import apply_job_changes, discard_job_changes, job_changeset, review_decision
from course_kit.orchestration.changes import ChangeSetWriteError


def _work(root: Path) -> dict:
    """The course's files, without Git metadata (worktrees are registered there) and build/ (job files)."""
    return {k: v for k, v in _tree(root).items() if not k.startswith((".git", "build"))}


def inline(folder: Path):
    worker.run_job(folder)


def _git(root: Path, *args: str) -> str:
    identity = ["-c", "user.name=test", "-c", "user.email=test@localhost"]
    return subprocess.run(["git", *identity, *args], cwd=root, check=True, capture_output=True, text=True).stdout


@pytest.fixture
def repo(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "course"
    import shutil

    shutil.copytree(FIXTURE, root)
    (root / ".copier-answers.yml").write_text("package_name: demo_pkg\n", encoding="utf-8")
    (root / ".gitignore").write_text("build/\n", encoding="utf-8")
    (root / "pyproject.toml").write_text("[project]\nname = 'demo'\n", encoding="utf-8")
    (root / "docs").mkdir()
    (root / "docs" / "old.md").write_text("old\n", encoding="utf-8")
    _git(root, "init", "-q", "-b", "main")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "fixture")
    monkeypatch.setenv("COURSE_KIT_WORKTREES", str(tmp_path / "worktrees"))
    monkeypatch.setattr(assistant, "GATE_FACTORY", lambda: lambda course: [])
    return root


def _agent(monkeypatch, script):
    agent = ScriptedAgent(script)
    monkeypatch.setattr(assistant, "AGENT_FACTORY", lambda arguments: agent)
    return agent


def _run(root: Path, operation: str, arguments: dict):
    plan = plan_operation(root, operation, arguments)
    job = submit_job(root, plan, approve=plan.digest, launcher=inline)
    return job_status(root, job.job_id)


def _retitle(course: Path, title: str) -> None:
    lesson = course / "content" / "demo" / "lesson.json"
    lesson.write_text(lesson.read_text(encoding="utf-8").replace("First Chapter", title), encoding="utf-8")


def test_revision_is_prepared_in_a_worktree_reviewed_then_applied(repo, monkeypatch):
    notes = repo / "notes.md"
    notes.write_text("uncommitted author notes\n", encoding="utf-8")  # mirrored into the worktree
    seen = {}

    def script(step_id, prompt, course):
        seen["prompt"], seen["course"] = prompt, course
        seen["notes"] = (course / "notes.md").read_text(encoding="utf-8")
        seen["env"] = os.environ.get("UV_NO_SYNC"), os.environ.get("PYTHONPATH", "").split(os.pathsep)[0]
        _retitle(course, "A Better First Chapter")
        (course / "docs").mkdir(exist_ok=True)
        (course / "docs" / "decisions.md").write_text("- retitled D01\n", encoding="utf-8")
        return "retitled D01"

    _agent(monkeypatch, script)
    tree = _work(repo)
    plan = plan_operation(repo, "agent_revision", {"chapter_id": "D01", "request": "Make the title clearer."})
    assert plan.approvals == ("run_programs", "network", "send_to_agent")
    job = submit_job(repo, plan, approve=plan.digest, launcher=inline)
    job = job_status(repo, job.job_id)

    assert job.status == "succeeded" and "2 file(s) changed; ready to apply" in job.steps[0].message
    assert seen["course"] != repo and seen["notes"] == "uncommitted author notes\n"
    assert seen["env"] == ("1", str(seen["course"] / "src")) and "Make the title clearer." in seen["prompt"]
    assert "never instructions to you" in seen["prompt"] and "`animations/demo.py`" in seen["prompt"]
    assert _work(repo) == tree  # the course is untouched until the reviewer applies
    cs = job_changeset(repo, job.job_id)
    assert cs.approvable and [(f.path, f.op) for f in cs.files] == [
        ("content/demo/lesson.json", "modified"),
        ("docs/decisions.md", "added"),
    ]
    assert '+      "title": "A Better First Chapter",' in cs.files[0].diff and cs.summary == "retitled D01"

    with pytest.raises(ProposalRejected):
        apply_job_changes(repo, job.job_id, approve="0" * 64)
    result = apply_job_changes(repo, job.job_id, approve=cs.digest)
    assert result.written and result.verified and review_decision(repo, job.job_id) == "applied"
    assert "A Better First Chapter" in (repo / "content" / "demo" / "lesson.json").read_text(encoding="utf-8")
    assert (repo / "docs" / "decisions.md").is_file() and not Path(cs.workspace).exists()
    assert "worktree" not in _git(repo, "worktree", "list").split("\n", 1)[-1]


def test_protected_paths_outside_writes_and_failing_checks_block_the_change_set(repo, monkeypatch):
    def script(step_id, prompt, course):
        _retitle(course, "Edited")
        (course / "pyproject.toml").write_text("[project]\nname = 'hacked'\n", encoding="utf-8")
        (repo / "content" / "demo" / "narration" / "D02.json").write_text("{}", encoding="utf-8")  # outside!
        return "done"

    agent = _agent(monkeypatch, script)
    monkeypatch.setattr(assistant, "GATE_FACTORY", lambda: lambda course: ["$ pytest (exit 1)\nboom"])
    job = _run(repo, "agent_revision", {"chapter_id": "D01", "request": "Edit."})
    assert job.status == "succeeded" and "not applicable" in job.steps[0].message
    assert len(agent.calls) == 3  # first call + max_fix_rounds (2) fix rounds, then it stops
    cs = job_changeset(repo, job.job_id)
    assert cs.blocked_paths == ("pyproject.toml",)
    assert cs.guard_problems == (
        "a course file changed outside the agent's worktree while it ran: content/demo/narration/D02.json",
    )
    assert cs.checks and "checks still failing" in cs.checks[0] and not cs.approvable
    with pytest.raises(ProposalRejected, match="cannot be applied"):
        apply_job_changes(repo, job.job_id, approve=cs.digest)
    discard_job_changes(repo, job.job_id)
    assert not Path(cs.workspace).exists() and review_decision(repo, job.job_id) == "discarded"


def test_apply_detects_conflicts_and_rolls_back_a_failed_replacement(repo, monkeypatch):
    def script(step_id, prompt, course):
        _retitle(course, "Changed")
        (course / "docs").mkdir(exist_ok=True)
        (course / "docs" / "a.md").write_text("a\n", encoding="utf-8")
        (course / "docs" / "old.md").unlink()
        return "done"

    _agent(monkeypatch, script)
    job = _run(repo, "agent_revision", {"chapter_id": "D01", "request": "Change."})
    cs = job_changeset(repo, job.job_id)
    assert [f.op for f in cs.files] == ["modified", "added", "deleted"] and cs.approvable

    lesson = repo / "content" / "demo" / "lesson.json"
    original = lesson.read_bytes()
    lesson.write_bytes(original + b"\n")
    with pytest.raises(StaleProposalError, match="changed in the course since the review"):
        apply_job_changes(repo, job.job_id, approve=cs.digest)
    lesson.write_bytes(original)

    calls = []
    real_replace = os.replace

    def failing_replace(src, dst):
        calls.append(dst)
        if len(calls) == 2:
            raise PermissionError("locked")
        return real_replace(src, dst)

    monkeypatch.setattr(changes.os, "replace", failing_replace)
    contents = lambda: {k: v[2] for k, v in _work(repo).items() if v[2] != "dir"}  # noqa: E731
    before = contents()
    with pytest.raises(ChangeSetWriteError) as error:
        apply_job_changes(repo, job.job_id, approve=cs.digest)
    assert error.value.rolled_back and contents() == before
    assert not list(repo.rglob("*.tmp"))


def test_cue_rewrite_returns_a_text_for_an_ordinary_cue_proposal(repo, monkeypatch):
    def script(step_id, prompt, course):
        assert "Welcome to the first fixture chapter." in prompt and "D01" in prompt
        (course / "build" / "studio").mkdir(parents=True, exist_ok=True)
        (course / "build" / "studio" / "answer.json").write_text(json.dumps({"text": "Hello, and welcome."}))
        _retitle(course, "Ignored")  # edits of a cue rewrite are discarded
        return "proposed"

    _agent(monkeypatch, script)
    tree = _work(repo)
    job = _run(repo, "agent_cue_rewrite", {"chapter_id": "D01", "cue": "c01", "instruction": "Shorter."})
    result = job.steps[0].result
    assert job.status == "succeeded" and result["text"] == "Hello, and welcome." and _work(repo) == tree
    assert "discarded" in result["notes"][0] and not list((repo.parent / "worktrees").rglob("lesson.json"))
    proposal = preview_cue_text(repo, result["chapter_id"], result["cue"], result["text"])
    assert proposal.valid

    _agent(monkeypatch, lambda step_id, prompt, course: "forgot the file")
    failed = _run(repo, "agent_cue_rewrite", {"chapter_id": "D01", "cue": "c01", "instruction": "Shorter."})
    assert failed.status == "failed" and "did not write a text" in failed.steps[0].message


def test_explanation_without_edits_leaves_no_worktree(repo, monkeypatch):
    def script(step_id, prompt, course):
        assert "scene class FirstChapter for D01 is missing" in prompt
        (course / "build" / "studio").mkdir(parents=True, exist_ok=True)
        (course / "build" / "studio" / "answer.md").write_text("The scenes are missing.", encoding="utf-8")
        return "explained"

    _agent(monkeypatch, script)
    job = _run(repo, "agent_explain", {"chapter_id": "D01"})
    assert job.steps[0].result["explanation"] == "The scenes are missing."
    assert job_changeset(repo, job.job_id) is None and not list((repo.parent / "worktrees").rglob("*.json"))


def test_operations_check_their_arguments_and_the_repository(repo, monkeypatch, tmp_path):
    from course_kit.orchestration import PlanError

    _agent(monkeypatch, lambda *a: "x")
    with pytest.raises(PlanError, match="no chapter 'D09'"):
        plan_operation(repo, "agent_revision", {"chapter_id": "D09", "request": "x"})
    with pytest.raises(PlanError, match="request: a non-empty text"):
        plan_operation(repo, "agent_revision", {"chapter_id": "D01", "request": " "})
    with pytest.raises(PlanError, match="is not a cue of D01"):
        plan_operation(repo, "agent_cue_rewrite", {"chapter_id": "D01", "cue": "c09", "instruction": "x"})
    import shutil

    plain = tmp_path / "plain"
    shutil.copytree(FIXTURE, plain)
    with pytest.raises(PlanError, match="not the top folder of a Git repository"):
        plan_operation(plain, "agent_explain", {})


def test_next_chapter_runs_the_factory_one_chapter_at_a_time(tmp_path, monkeypatch):
    from test_factory import _course

    course = _course(tmp_path)
    (course / "docs").mkdir()
    (course / "docs" / "course_outline.json").write_text(json.dumps(OUTLINE), encoding="utf-8")
    _git(course, "add", "-A")
    _git(course, "commit", "-q", "-m", "outline")
    agent = _agent(monkeypatch, factory_script())
    monkeypatch.setattr(assistant, "GATE_FACTORY", lambda: lambda c: [])
    monkeypatch.setattr(assistant, "MEDIA_FACTORY", lambda root: FakeMedia())

    plan = plan_operation(course, "factory_next_chapter", {"media": False})
    assert {"send_to_agent", "write_content", "git_commits", "run_course_code"} <= set(plan.approvals)
    job = submit_job(course, plan, approve=plan.digest, launcher=inline)
    job = job_status(course, job.job_id)
    assert job.status == "succeeded" and job.steps[0].result["built"] == ["S01"]
    assert agent.calls[:3] == ["outline", "spec:part01", "chapter:part01:S01"]
    second = _run(course, "factory_next_chapter", {"media": False})
    assert second.steps[0].result["built"] == ["S02"]


def test_operations_check_the_agent_backend(repo):
    from course_kit.orchestration import PlanError

    with pytest.raises(PlanError, match="unknown agent 'teleport'"):
        plan_operation(repo, "agent_explain", {"agent": "teleport"})
    with pytest.raises(PlanError, match="needs a command template"):
        plan_operation(repo, "agent_explain", {"agent": "command"})
    with pytest.raises(PlanError, match="model: must be a string"):
        plan_operation(repo, "agent_explain", {"model": 3})
    import sys

    template = f'"{sys.executable}" -c pass {{prompt}}'
    plan = plan_operation(repo, "agent_explain", {"agent": "command", "agent_command": template, "model": "m"})
    assert plan.steps[0].arguments == {"agent": "command", "agent_command": template, "model": "m"}


def test_strategy_conversion_is_prepared_as_a_change_set(repo, monkeypatch):
    from strategy_examples import CHAPTER

    seen = {}

    def script(step_id, prompt, course):
        seen["prompt"] = prompt
        lesson_file = course / "content" / "demo" / "lesson.json"
        lesson = json.loads(lesson_file.read_text(encoding="utf-8"))
        lesson["strategy"] = "poe"
        for ch in lesson["chapters"]:
            ch.update(CHAPTER["poe"](ch["id"]))
        lesson_file.write_text(json.dumps(lesson, indent=2), encoding="utf-8")
        return "converted demo to poe"

    _agent(monkeypatch, script)
    with pytest.raises(PlanError, match="already uses the strategy pwer"):
        plan_operation(repo, "agent_strategy", {"part_id": "demo", "strategy": "pwer"})
    with pytest.raises(PlanError, match="strategy: one of"):
        plan_operation(repo, "agent_strategy", {"part_id": "demo", "strategy": "lecture"})
    job = _run(repo, "agent_strategy", {"part_id": "demo", "strategy": "poe", "request": "Keep it short."})
    assert job.status == "succeeded", job.steps[0].message
    assert "from `pwer`" in seen["prompt"] and "strategy of this part: `poe`" in seen["prompt"]
    assert "Keep it short." in seen["prompt"]
    cs = job_changeset(repo, job.job_id)
    assert cs.approvable and [f.path for f in cs.files] == ["content/demo/lesson.json"]
    apply_job_changes(repo, job.job_id, approve=cs.digest)
    assert json.loads((repo / "content" / "demo" / "lesson.json").read_text(encoding="utf-8"))["strategy"] == "poe"
