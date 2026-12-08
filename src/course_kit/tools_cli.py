"""``course-kit tools``: list, describe and run the educational tools of the current course.

    course-kit tools list [--json]
    course-kit tools describe NAME [--json]
    course-kit tools run NAME [--arg KEY=VALUE ...] [--json] [--approve DIGEST [--detach]]

``run`` prints what the equivalent command prints (or the structured result with ``--json``) and
exits with its exit code. A tool that changes something is planned first: ``run`` prints the plan,
the approvals it needs and its digest, and exits 3; with ``--approve DIGEST`` the plan runs as a job
(``course-kit jobs``). A list argument takes one ``--arg`` per item (``--arg chapters=S01 --arg chapters=S02``).
"""

from __future__ import annotations

import argparse
import json

from course_kit.registry import project_root


def _root_or_none():
    try:
        return project_root()
    except FileNotFoundError:
        return None


def _parse_args(spec, pairs: list[str]) -> tuple[dict, list[str]]:
    values: dict = {}
    problems = []
    for pair in pairs or []:
        key, sep, raw = pair.partition("=")
        if not sep or not key:
            problems.append(f"--arg {pair!r}: expected KEY=VALUE")
            continue
        try:
            kind = spec.param(key).kind
        except KeyError:
            kind = "str"  # unknown keys are reported by the registry's validation
        if kind == "list[str]":
            values.setdefault(key, []).append(raw)
        elif kind == "int":
            try:
                values[key] = int(raw)
            except ValueError:
                values[key] = raw
        elif kind == "number":
            try:
                values[key] = float(raw)
            except ValueError:
                values[key] = raw
        elif kind == "bool":
            values[key] = {"true": True, "false": False}.get(raw.lower(), raw)
        else:
            values[key] = raw
    return values, problems


def cmd_tools_list(args) -> int:
    from course_kit.tools import list_tools

    catalog = list_tools(_root_or_none())
    if args.json:
        payload = {
            "tools": [t.to_dict() for t in catalog.tools],
            "diagnostics": [d.message for d in catalog.diagnostics],
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        for t in catalog.tools:
            mark = "run " if t.invocable else "info"
            print(
                f"{mark} {t.name:<20} {t.title} [{', '.join(t.effects)}]{' (course)' if t.source == 'course' else ''}"
            )
        for d in catalog.diagnostics:
            print(d.message)
    return 1 if catalog.diagnostics else 0


def cmd_tools_describe(args) -> int:
    from course_kit.tools import UnknownToolError, describe_tool

    try:
        spec = describe_tool(args.name, _root_or_none())
    except UnknownToolError as exc:
        print(exc)
        return 2
    if args.json:
        print(json.dumps(spec.to_dict(), indent=2, ensure_ascii=False))
        return 0
    print(f"{spec.name}: {spec.title}")
    print(f"  {spec.summary}")
    print(f"  effects: {', '.join(spec.effects)}; invocable: {'yes' if spec.invocable else 'no'}")
    if spec.requires:
        print(f"  requires the extras: {', '.join(spec.requires)}")
    if spec.binds:
        print(f"  binds {spec.binds} with {json.dumps(spec.presets)}")
    if spec.cli:
        print(f"  command: {spec.cli}")
    for p in spec.parameters:
        print(f"  --arg {p.name}=...  {p.kind}{' (required)' if p.required else ''}  {p.description}")
    if spec.note:
        print(f"  note: {spec.note}")
    return 0


def cmd_tools_run(args) -> int:
    from course_kit.tools import UnknownToolError, describe_tool, invoke_tool

    root = project_root()
    try:
        spec = describe_tool(args.name, root)
    except UnknownToolError as exc:
        print(exc)
        return 2
    values, problems = _parse_args(spec, args.arg)
    if problems:
        print("\n".join(problems))
        return 2
    bound = describe_tool(spec.binds, root) if spec.binds else spec
    if not (bound.invocable and tuple(bound.effects) == ("read",)):
        return _run_planned(root, args, values)
    result = invoke_tool(root, args.name, values)
    if args.json:
        print(result.to_json())
    else:
        for line in result.lines:
            print(line)
        if not result.lines or result.status in ("invalid_arguments", "error"):
            for d in result.diagnostics:
                print(d.message)
    return result.exit_code


def _run_planned(root, args, values: dict) -> int:
    """A tool that changes something: print its plan (exit 3), or run it when ``--approve`` names the digest."""
    import json as _json

    from course_kit.jobs_cli import follow
    from course_kit.orchestration import ApprovalError, JobError, PlanError, plan_tools, submit_job

    try:
        plan = plan_tools(root, [(args.name, values)])
    except PlanError as exc:
        print(exc)
        return 2
    if not args.approve:
        if args.json:
            print(_json.dumps(plan.to_dict(), indent=2, ensure_ascii=False))
        else:
            print("\n".join(plan.describe()))
            print(f"to run it: course-kit tools run {args.name} ... --approve {plan.digest}")
        return 3
    try:
        job = submit_job(root, plan, approve=args.approve)
    except (ApprovalError, JobError) as exc:
        print(exc)
        return 2
    print(f"job {job.job_id} started (course-kit jobs show {job.job_id})")
    return 0 if args.detach else follow(root, job.job_id)


def add_parsers(sub) -> None:
    tools = sub.add_parser(
        "tools",
        help="list, describe and run the course's educational tools (read-only in this version)",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    tsub = tools.add_subparsers(dest="tools_command", required=True)
    p = tsub.add_parser("list", help="engine and course-declared tools")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.set_defaults(func=cmd_tools_list)
    p = tsub.add_parser("describe", help="one tool: summary, effects, arguments")
    p.add_argument("name")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.set_defaults(func=cmd_tools_describe)
    p = tsub.add_parser("run", help="run a read-only tool, or plan (and with --approve run) any other tool")
    p.add_argument("name")
    p.add_argument("--arg", action="append", metavar="KEY=VALUE", help="tool argument (repeatable)")
    p.add_argument("--json", action="store_true", help="print the structured result (or the plan)")
    p.add_argument("--approve", metavar="DIGEST", help="run a planned tool whose plan has this digest")
    p.add_argument("--detach", action="store_true", help="with --approve: return once the job has started")
    p.set_defaults(func=cmd_tools_run)
