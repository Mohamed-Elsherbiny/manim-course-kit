"""``course-kit media``: plan and run incremental media builds for the current course.

    course-kit media plan [--part ID ...] [--chapter ID ...] [--quality draft|final] [--include-unverified] [--json]
    course-kit media update [same options] [--approve DIGEST] [--detach]

``plan`` lists what is stale or missing and the actions that rebuild it (scripts, cue audio, renders,
packaging), in the order the engine requires; it exits 0 when everything is up to date, else 1.
``update`` turns the plan into an execution plan: without ``--approve`` it prints the steps, the
approvals and the digest (exit 3); with ``--approve DIGEST`` it runs them as a job (``course-kit jobs``).
Videos rendered before render inputs were recorded are *unverified*: they are rebuilt only with
``--include-unverified``.
"""

from __future__ import annotations

import argparse
import json

from course_kit.registry import project_root


def _plan(args):
    from course_kit.authoring import plan_build

    return plan_build(
        project_root(),
        parts=args.part,
        chapters=args.chapter,
        quality=args.quality,
        include_unverified=args.include_unverified,
    )


def cmd_media_plan(args) -> int:
    plan = _plan(args)
    if args.json:
        payload = {
            "actions": [
                {"tool": a.tool, "arguments": a.arguments, "part": a.part_id, "chapter": a.chapter_id,
                 "reasons": list(a.reasons)}
                for a in plan.actions
            ],
            "unverified": list(plan.unverified),
            "blocked": list(plan.blocked),
            "chapters": [
                {"part": c.part_id, "chapter": c.chapter_id, "quality": c.quality, "actions": list(c.actions),
                 "reusable": list(c.reusable),
                 "artifacts": [{"kind": a.kind, "cue": a.cue, "status": a.status, "evidence": a.evidence,
                                "detail": a.detail} for a in c.artifacts.items]}
                for c in plan.chapters
            ],
        }  # fmt: skip
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(
            "\n".join(plan.lines()) if plan.actions or plan.unverified or plan.blocked else "everything is up to date"
        )
    return 0 if plan.up_to_date else 1


def cmd_media_update(args) -> int:
    from course_kit.jobs_cli import follow
    from course_kit.orchestration import ApprovalError, JobError, PlanError, plan_tools, submit_job

    build = _plan(args)
    if build.up_to_date:
        print(
            "everything is up to date" + (f"; {len(build.unverified)} unverified video(s)" if build.unverified else "")
        )
        return 0
    try:
        plan = plan_tools(project_root(), build.to_calls(), title="media update")
    except PlanError as exc:
        print(exc)
        return 2
    if not args.approve:
        print("\n".join(build.lines()))
        print("\n".join(plan.describe()))
        print(f"to run it: course-kit media update ... --approve {plan.digest}")
        return 3
    try:
        job = submit_job(project_root(), plan, approve=args.approve)
    except (ApprovalError, JobError) as exc:
        print(exc)
        return 2
    print(f"job {job.job_id} started (course-kit jobs show {job.job_id})")
    return 0 if args.detach else follow(project_root(), job.job_id)


def add_parsers(sub) -> None:
    media = sub.add_parser(
        "media",
        help="plan (and with approval run) incremental builds of scripts, cue audio and videos",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    msub = media.add_subparsers(dest="media_command", required=True)

    def options(p):
        p.add_argument("--part", action="append", help="part id (repeatable); default: every part")
        p.add_argument("--chapter", action="append", help="chapter id (repeatable); default: every chapter")
        p.add_argument("--quality", choices=["draft", "final"], help="default: the quality recorded per chapter")
        p.add_argument("--include-unverified", action="store_true", help="also re-render videos of unknown freshness")

    p = msub.add_parser("plan", help="what is stale or missing, and the actions that rebuild it")
    options(p)
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.set_defaults(func=cmd_media_plan)
    p = msub.add_parser("update", help="run the plan as a job, after approval of its digest")
    options(p)
    p.add_argument("--approve", metavar="DIGEST", help="the digest printed without --approve")
    p.add_argument("--detach", action="store_true", help="return once the job has started")
    p.set_defaults(func=cmd_media_update)
