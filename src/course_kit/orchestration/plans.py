"""Execution plans: validated tool calls and operations, with the approvals they need and a digest.

A plan is built from fresh reads of the course; every argument is validated with the tool registry's
validator before anything can run. Chapter-scoped media tools are split into one step per chapter,
so a resumed job repeats only what did not finish. ``basis`` records the content the plan was derived
from (every JSON file under ``content/`` and every scene module), and ``digest`` covers the whole
plan: approving the digest approves exactly these steps on this content.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import replace
from pathlib import Path

import course_kit
from course_kit.authoring.project import course_root, read_course
from course_kit.orchestration.model import EFFECT_APPROVALS, ExecutionPlan, Limits, PlanError, PlanStep

Root = str | os.PathLike
# Tools whose chapter list becomes one step per chapter (an empty list means every chapter of the part).
PER_CHAPTER = ("render_chapters", "narration_generate", "package_videos")


def content_basis(root: Path) -> dict[str, str]:
    """SHA-256 of every JSON file under ``content/`` and every ``animations/*.py`` (paths relative, ``/``)."""
    found: dict[str, str] = {}
    files = [*sorted((root / "content").rglob("*.json")), *sorted((root / "animations").glob("*.py"))]
    for path in files:
        if path.is_file():
            found[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return found


def basis_changes(before: dict, after: dict) -> list[str]:
    changed = [f"changed: {p}" for p in sorted(before) if p in after and before[p] != after[p]]
    changed += [f"removed: {p}" for p in sorted(before) if p not in after]
    changed += [f"added: {p}" for p in sorted(after) if p not in before]
    return changed


def approvals_for(effects, arguments: dict | None = None) -> tuple[str, ...]:
    found = {EFFECT_APPROVALS[e] for e in effects if e in EFFECT_APPROVALS}
    if (arguments or {}).get("overwrite_recordings"):
        found.add("destructive")
    from course_kit.orchestration.model import APPROVALS

    return tuple(a for a in APPROVALS if a in found)


def _chapters_of(root: Path, part: str) -> list[str]:
    from course_kit.authoring.project import read_part

    return read_part(root, read_course(root), part).chapter_ids()


def _tool_steps(root: Path, catalog, name: str, arguments: dict, index: int) -> list[PlanStep]:
    from course_kit.orchestration.commands import EXECUTABLE
    from course_kit.tools import UnknownToolError
    from course_kit.tools.arguments import validate_arguments

    try:
        spec = catalog.get(name)
    except UnknownToolError as exc:
        raise PlanError(str(exc)) from exc
    bound = catalog.get(spec.binds) if spec.binds else spec
    if not bound.invocable and bound.name not in EXECUTABLE:
        raise PlanError(f"{name}: {bound.note or 'cannot run through a plan'}")
    overlap = sorted(set(arguments) & set(spec.presets))
    if overlap:
        raise PlanError(f"{name}: {', '.join(overlap)} fixed by the course declaration")
    values, problems = validate_arguments(bound, root, {**spec.presets, **arguments})
    if problems:
        raise PlanError(f"{name}: invalid arguments: " + "; ".join(d.message for d in problems), tuple(problems))
    if bound.name == "narration_generate" and values.get("cues") and len(values.get("chapters") or []) != 1:
        raise PlanError(f"{name}: cues need exactly one chapter")
    effects = tuple(bound.effects)
    approvals = approvals_for(effects, values)
    if bound.name in PER_CHAPTER:
        chapters = values.get("chapters") or _chapters_of(root, values["part"])
        return [
            PlanStep(
                f"{index:02d}-{bound.name}-{values['part']}-{ch}",
                "tool",
                bound.name,
                {**values, "chapters": [ch]},
                effects,
                approvals,
                title=f"{bound.title}: {values['part']}/{ch}",
            )
            for ch in chapters
        ]
    return [PlanStep(f"{index:02d}-{bound.name}", "tool", bound.name, values, effects, approvals, title=bound.title)]


def _finish(root: Path, title: str, steps: list[PlanStep], limits: Limits | None) -> ExecutionPlan:
    limits = limits or Limits()
    if not steps:
        raise PlanError("the plan has no steps")
    if len(steps) > limits.max_steps:
        raise PlanError(f"the plan has {len(steps)} steps (limit {limits.max_steps})")
    plan = ExecutionPlan(root, title, tuple(steps), limits, content_basis(root), course_kit.__version__)
    return replace(plan, digest=plan.compute_digest())


def plan_tools(
    root: Root, calls: list[tuple[str, dict]], *, title: str = "", limits: Limits | None = None
) -> ExecutionPlan:
    """A plan running the tool ``calls`` (name, arguments) in order. :class:`PlanError` when a tool is
    unknown, cannot run through a plan, or gets invalid arguments; nothing runs here."""
    from course_kit.tools import list_tools

    root = course_root(root)
    catalog = list_tools(root)
    steps: list[PlanStep] = []
    for i, (name, arguments) in enumerate(calls, start=1):
        if not isinstance(arguments, dict):
            raise TypeError("arguments must be a dict")
        steps += _tool_steps(root, catalog, name, arguments, i)
    return _finish(root, title or ", ".join(name for name, _ in calls), steps, limits)


def plan_operation(
    root: Root, operation: str, arguments: dict, *, title: str = "", limits: Limits | None = None
) -> ExecutionPlan:
    """A one-step plan running an orchestration operation (see :mod:`course_kit.orchestration.operations`)."""
    from course_kit.orchestration.operations import OPERATIONS

    root = course_root(root)
    if operation not in OPERATIONS:
        raise PlanError(f"no operation {operation!r} (available: {', '.join(sorted(OPERATIONS))})")
    op = OPERATIONS[operation]
    problems = op.check(root, arguments)
    if problems:
        raise PlanError(f"{operation}: " + "; ".join(problems))
    step = PlanStep(
        f"01-{operation}", "operation", operation, dict(arguments), op.effects, approvals_for(op.effects),
        title=op.title,
    )  # fmt: skip
    return _finish(root, title or op.title, [step], limits)


def check_plan(root: Root, plan: ExecutionPlan) -> list[str]:
    """Why ``plan`` may not run now (empty: it may): another course, a tampered plan, or changed content."""
    root = course_root(root)
    if Path(plan.root) != root:
        return [f"the plan is for {plan.root}, not {root}"]
    if plan.compute_digest() != plan.digest:
        return ["the plan does not match its digest (it was modified after it was built)"]
    changes = basis_changes(plan.basis, content_basis(root))
    return [f"the course changed since the plan was built ({c})" for c in changes]
