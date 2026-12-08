"""Types of the orchestration layer: approvals, plans, limits and jobs (standard library only)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

# What a reviewer approves, derived from the declared effects of the planned tools.
APPROVALS = {
    "write_content": "overwrites authored content files (content/)",
    "write_files": "writes generated files under build/ or docs/",
    "replace_media": "replaces packaged media in assets/ (videos, captions, audio)",
    "run_course_code": "runs the course's own Python code (scenes, generators) in its environment",
    "run_programs": "runs external programs",
    "synthesize": "runs local speech synthesis (minutes; CPU or GPU)",
    "network": "downloads files from the internet",
    "send_to_agent": "sends course content and source material to the agent (the GitHub Copilot service, "
    "or the agent program you configured)",
    "git_commits": "creates commits in the course's Git repository",
    "destructive": "deletes or overwrites instructor recordings",
}
EFFECT_APPROVALS = {
    "write:content": "write_content",
    "write:docs": "write_files",
    "write:build": "write_files",
    "write:artifacts": "replace_media",
    "render": "run_course_code",
    "subprocess": "run_programs",
    "synthesize": "synthesize",
    "network": "network",
    "agent": "send_to_agent",
    "git": "git_commits",
    "course_code": "run_course_code",
}

# Job and step statuses.
QUEUED, RUNNING, SUCCEEDED, FAILED, CANCELLED, INTERRUPTED, STALE = (
    "queued",
    "running",
    "succeeded",
    "failed",
    "cancelled",
    "interrupted",
    "stale",
)
PENDING, SKIPPED = "pending", "skipped"
ACTIVE = (QUEUED, RUNNING)
RESUMABLE = (FAILED, INTERRUPTED, CANCELLED)
JOB_FORMAT = 1


class PlanError(ValueError):
    """A plan cannot be built (unknown tool, invalid arguments, tool not executable); ``diagnostics`` say why."""

    def __init__(self, message: str, diagnostics: tuple = ()):
        super().__init__(message)
        self.diagnostics = tuple(diagnostics)


class ApprovalError(PermissionError):
    """The approval does not match the plan, or the plan no longer matches the course."""


class JobError(RuntimeError):
    """A job cannot be submitted, resumed or found (``busy``: another writing job is active)."""


@dataclass(frozen=True)
class Limits:
    max_steps: int = 100
    step_timeout_s: float = 3600.0
    job_timeout_s: float = 6 * 3600.0
    max_agent_calls: int = 4
    max_fix_rounds: int = 2
    premium_budget: float | None = None


@dataclass(frozen=True)
class PlanStep:
    """One unit of work. ``kind``: ``tool`` (a catalog tool) or ``operation`` (an orchestration operation,
    such as an agent request). ``approvals`` are the categories of :data:`APPROVALS` it needs."""

    step_id: str
    kind: str
    tool: str
    arguments: dict
    effects: tuple[str, ...]
    approvals: tuple[str, ...]
    reason: str = ""
    title: str = ""

    def to_dict(self) -> dict:
        return {**asdict(self), "effects": list(self.effects), "approvals": list(self.approvals)}

    @classmethod
    def from_dict(cls, data: dict) -> PlanStep:
        return cls(**{**data, "effects": tuple(data["effects"]), "approvals": tuple(data["approvals"])})


@dataclass(frozen=True)
class ExecutionPlan:
    """Steps to run in order on ``root``. ``basis`` maps the content files the plan was derived from to
    their SHA-256; ``digest`` covers everything, so approving it approves exactly these steps on this content."""

    root: Path
    title: str
    steps: tuple[PlanStep, ...]
    limits: Limits
    basis: dict
    engine_version: str
    digest: str = ""

    @property
    def approvals(self) -> tuple[str, ...]:
        found = {a for s in self.steps for a in s.approvals}
        return tuple(a for a in APPROVALS if a in found)

    @property
    def read_only(self) -> bool:
        return not self.approvals

    def payload(self) -> dict:
        return {
            "format": JOB_FORMAT,
            "root": str(self.root),
            "title": self.title,
            "steps": [s.to_dict() for s in self.steps],
            "limits": asdict(self.limits),
            "basis": dict(sorted(self.basis.items())),
            "engine_version": self.engine_version,
        }

    def compute_digest(self) -> str:
        text = json.dumps(self.payload(), sort_keys=True, ensure_ascii=False, default=repr)
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def to_dict(self) -> dict:
        return {**self.payload(), "digest": self.digest, "approvals": list(self.approvals)}

    @classmethod
    def from_dict(cls, data: dict) -> ExecutionPlan:
        return cls(
            root=Path(data["root"]),
            title=data["title"],
            steps=tuple(PlanStep.from_dict(s) for s in data["steps"]),
            limits=Limits(**data["limits"]),
            basis=dict(data["basis"]),
            engine_version=data["engine_version"],
            digest=data.get("digest", ""),
        )

    def describe(self) -> list[str]:
        """Human-readable lines: steps, approvals and the digest to approve."""
        lines = [f"plan: {self.title} ({len(self.steps)} step(s))"]
        lines += [f"  {i}. {s.title or s.tool} {json.dumps(s.arguments)}" for i, s in enumerate(self.steps, 1)]
        if self.approvals:
            lines.append("needs approval for:")
            lines += [f"  - {a}: {APPROVALS[a]}" for a in self.approvals]
        else:
            lines.append("read-only: needs no approval")
        lines.append(f"digest: {self.digest}")
        return lines


@dataclass(frozen=True)
class StepRecord:
    step_id: str
    status: str = PENDING
    exit_code: int | None = None
    started: str = ""
    finished: str = ""
    duration_s: float = 0.0
    log: str = ""
    message: str = ""
    result: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Job:
    """A job as recorded in ``build/studio/jobs/<job_id>/job.json``; ``status`` is the effective status
    (a running job whose worker died reads as ``interrupted``)."""

    job_id: str
    root: Path
    folder: Path
    title: str
    plan_digest: str
    status: str
    created: str
    started: str
    finished: str
    heartbeat: str
    steps: tuple[StepRecord, ...]
    error: str = ""
    worker_pid: int | None = None

    @property
    def active(self) -> bool:
        return self.status in ACTIVE

    def step(self, step_id: str) -> StepRecord:
        for s in self.steps:
            if s.step_id == step_id:
                return s
        raise KeyError(step_id)
