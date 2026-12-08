"""Orchestration: approved execution plans, jobs run by a detached worker, agent workspaces and change sets.

Standard library only on import. Nothing runs until a reviewer approves a plan's digest:

    from course_kit.orchestration import plan_tools, submit_job, job_status

    plan = plan_tools("../my_course", [("write_scripts", {"part": "part01"})])
    print("\\n".join(plan.describe()))  # steps, approvals, digest
    job = submit_job("../my_course", plan, approve=plan.digest)  # after the reviewer's decision
    job_status("../my_course", job.job_id).status

This is not a sandbox: approved commands and agents run with the user's rights (ADR 0005).
"""

from course_kit.orchestration.jobs import (
    JOBS_DIR,
    LOCK_FILE,
    STUDIO_DIR,
    active_job,
    cancel_job,
    job_plan,
    job_status,
    list_jobs,
    prune_jobs,
    read_log,
    resume_job,
    submit_job,
    wait_job,
)
from course_kit.orchestration.model import (
    APPROVALS,
    ApprovalError,
    ExecutionPlan,
    Job,
    JobError,
    Limits,
    PlanError,
    PlanStep,
    StepRecord,
)
from course_kit.orchestration.plans import check_plan, content_basis, plan_operation, plan_tools

__all__ = [
    "APPROVALS",
    "JOBS_DIR",
    "LOCK_FILE",
    "STUDIO_DIR",
    "ApprovalError",
    "ExecutionPlan",
    "Job",
    "JobError",
    "Limits",
    "PlanError",
    "PlanStep",
    "StepRecord",
    "active_job",
    "cancel_job",
    "check_plan",
    "content_basis",
    "job_plan",
    "job_status",
    "list_jobs",
    "plan_operation",
    "plan_tools",
    "prune_jobs",
    "read_log",
    "resume_job",
    "submit_job",
    "wait_job",
]
