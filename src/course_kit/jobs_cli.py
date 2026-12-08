"""``course-kit jobs``: approved jobs of the current course (or ``--course DIR``).

    course-kit jobs list
    course-kit jobs show JOB_ID
    course-kit jobs log JOB_ID [STEP_ID]
    course-kit jobs cancel JOB_ID
    course-kit jobs resume JOB_ID --approve DIGEST [--detach]

Jobs are started by ``course-kit tools run NAME --approve DIGEST``, ``course-kit media update`` and
Course Studio; their files are in ``build/studio/jobs/``.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from course_kit.registry import project_root


def _root(args) -> Path:
    return Path(args.course).resolve() if getattr(args, "course", None) else project_root()


def print_job(job) -> None:
    print(f"{job.job_id}  {job.status}  {job.title}")
    for s in job.steps:
        code = "" if s.exit_code is None else f" exit {s.exit_code}"
        print(f"  {s.status:<11} {s.step_id}{code}{f'  {s.message}' if s.message else ''}")
    if job.error:
        print(f"  error: {job.error}")


def follow(root: Path, job_id: str) -> int:
    """Print step logs while the job runs; exit 0 when it succeeded."""
    from course_kit.orchestration import job_status, read_log

    offsets: dict[str, int] = {}
    while True:
        job = job_status(root, job_id)
        for step in job.steps:
            if step.status == "pending":
                continue
            text, offsets[step.step_id] = read_log(root, job_id, step.step_id, offsets.get(step.step_id, 0))
            if text:
                print(text, end="", flush=True)
        if not job.active:
            print_job(job)
            return 0 if job.status == "succeeded" else 1
        time.sleep(0.5)


def cmd_list(args) -> int:
    from course_kit.orchestration import list_jobs

    jobs = list_jobs(_root(args))
    if not jobs:
        print("no jobs")
    for job in jobs:
        done = sum(s.status == "succeeded" for s in job.steps)
        print(f"{job.job_id}  {job.status:<11} {done}/{len(job.steps)} steps  {job.title}")
    return 0


def cmd_show(args) -> int:
    from course_kit.orchestration import JobError, job_status

    try:
        print_job(job_status(_root(args), args.job_id))
    except JobError as exc:
        print(exc)
        return 2
    return 0


def cmd_log(args) -> int:
    from course_kit.orchestration import JobError, job_status, read_log

    root = _root(args)
    try:
        job = job_status(root, args.job_id)
    except JobError as exc:
        print(exc)
        return 2
    steps = [args.step] if args.step else [s.step_id for s in job.steps if s.status != "pending"]
    for step in steps:
        print(f"== {step}")
        print(read_log(root, args.job_id, step)[0], end="")
    return 0


def cmd_cancel(args) -> int:
    from course_kit.orchestration import JobError, cancel_job

    try:
        print_job(cancel_job(_root(args), args.job_id))
    except JobError as exc:
        print(exc)
        return 2
    return 0


def cmd_resume(args) -> int:
    from course_kit.orchestration import ApprovalError, JobError, resume_job

    root = _root(args)
    try:
        job = resume_job(root, args.job_id, approve=args.approve)
    except (ApprovalError, JobError) as exc:
        print(exc)
        return 2
    print(f"job {job.job_id} resumed")
    return 0 if args.detach else follow(root, job.job_id)


def add_parsers(sub) -> None:
    jobs = sub.add_parser(
        "jobs",
        help="list, show, cancel and resume approved jobs (build/studio/jobs)",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    jsub = jobs.add_subparsers(dest="jobs_command", required=True)

    def course(p):
        p.add_argument("--course", help="course folder (default: the current course)")

    p = jsub.add_parser("list", help="jobs of the course, newest first")
    course(p)
    p.set_defaults(func=cmd_list)
    p = jsub.add_parser("show", help="status of one job and its steps")
    p.add_argument("job_id")
    course(p)
    p.set_defaults(func=cmd_show)
    p = jsub.add_parser("log", help="output of a job's steps")
    p.add_argument("job_id")
    p.add_argument("step", nargs="?", help="one step id (default: every step that ran)")
    course(p)
    p.set_defaults(func=cmd_log)
    p = jsub.add_parser("cancel", help="stop a running job")
    p.add_argument("job_id")
    course(p)
    p.set_defaults(func=cmd_cancel)
    p = jsub.add_parser("resume", help="run the unfinished steps of a failed, interrupted or cancelled job")
    p.add_argument("job_id")
    p.add_argument("--approve", required=True, metavar="DIGEST", help="the digest of the job's plan")
    p.add_argument("--detach", action="store_true", help="return immediately instead of following the job")
    course(p)
    p.set_defaults(func=cmd_resume)
