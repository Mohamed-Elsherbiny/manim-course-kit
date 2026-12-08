"""Discover and invoke tools for an explicit course root."""

from __future__ import annotations

import importlib
import os
import time

from course_kit.authoring.model import CourseContentError, Diagnostic, NotACourseError
from course_kit.authoring.project import course_root
from course_kit.tools import builtin
from course_kit.tools.arguments import validate_arguments
from course_kit.tools.model import ERROR, INVALID_ARGUMENTS, READ_ONLY, ToolCatalog, ToolResult, ToolSpec

Root = str | os.PathLike


def list_tools(root: Root | None = None) -> ToolCatalog:
    """Engine tools, plus the tools the course declares in ``content/tools.json`` when ``root`` is given.

    Invalid course declarations are left out and reported in ``diagnostics``. Nothing is written.
    """
    if root is None:
        return ToolCatalog(builtin.ENGINE_TOOLS)
    from course_kit.tools.declared import load_declarations

    declared, diagnostics = load_declarations(course_root(root))
    return ToolCatalog(tuple(sorted(builtin.ENGINE_TOOLS + declared, key=lambda t: t.name)), tuple(diagnostics))


def describe_tool(name: str, root: Root | None = None) -> ToolSpec:
    """One tool's specification (``UnknownToolError`` when there is none)."""
    return list_tools(root).get(name)


def _implementation(spec: ToolSpec):
    module, _, function = spec.implementation.partition(":")
    if not module.startswith("course_kit.") or not function:
        raise ValueError(f"{spec.name}: implementation {spec.implementation!r} is not an engine function")
    return getattr(importlib.import_module(module), function)


def invoke_tool(root: Root, name: str, arguments: dict | None = None) -> ToolResult:
    """Run one read-only tool on the course at ``root`` with validated ``arguments``.

    ``root`` is required (``$COURSE_ROOT`` and the working folder are never used). ``TypeError`` for a
    missing root or arguments that are not a dict, ``UnknownToolError`` for an unknown name. Every
    other outcome is a :class:`ToolResult`: ``invalid_arguments`` (nothing ran, exit code 2),
    ``error`` (not a course, unloadable content, or a tool that cannot be invoked in this phase),
    else ``ok`` or ``problems`` with the command's exit code and printed lines.
    """
    if root is None or str(root) == "":
        raise TypeError("an explicit course root is required")
    arguments = {} if arguments is None else arguments
    if not isinstance(arguments, dict):
        raise TypeError("arguments must be a dict of argument name -> value")
    t0 = time.perf_counter()

    def result(spec_name, resolved, args, status, exit_code, diagnostics=(), data=None, lines=()) -> ToolResult:
        return ToolResult(
            spec_name,
            resolved,
            args,
            status,
            exit_code,
            data or {},
            tuple(diagnostics),
            tuple(lines),
            time.perf_counter() - t0,
        )

    try:
        resolved = course_root(root)
    except NotACourseError as exc:
        builtin_names = [t.name for t in builtin.ENGINE_TOOLS]
        if name not in builtin_names:
            raise
        return result(name, None, dict(arguments), ERROR, 1, [Diagnostic("error", str(exc))])
    try:
        catalog = list_tools(resolved)
    except CourseContentError as exc:
        return result(name, resolved, dict(arguments), ERROR, 1, [Diagnostic("error", str(exc), exc.file)])
    spec = catalog.get(name)
    if not spec.invocable:
        return result(name, resolved, dict(arguments), ERROR, 1, [Diagnostic("error", f"{name}: {spec.note}")])
    if tuple(spec.effects) != READ_ONLY:
        message = (
            f"{name}: effects {', '.join(spec.effects)} need an approved execution plan (course_kit.orchestration)"
        )
        return result(name, resolved, dict(arguments), ERROR, 1, [Diagnostic("error", message)])
    overlap = sorted(set(arguments) & set(spec.presets))
    if overlap:
        diagnostics = [
            Diagnostic(
                "error", f"{key}: fixed to {spec.presets[key]!r} by the course declaration", field=f"arguments.{key}"
            )
            for key in overlap
        ]
        return result(name, resolved, dict(arguments), INVALID_ARGUMENTS, 2, diagnostics)
    try:
        bound = catalog.get(spec.binds) if spec.binds else spec
        values, problems = validate_arguments(bound, resolved, {**spec.presets, **arguments})
    except CourseContentError as exc:
        return result(name, resolved, dict(arguments), ERROR, 1, [Diagnostic("error", str(exc), exc.file)])
    if problems:
        return result(name, resolved, dict(arguments), INVALID_ARGUMENTS, 2, problems)
    try:
        outcome = _implementation(bound)(resolved, **values)
    except CourseContentError as exc:
        return result(name, resolved, values, ERROR, 1, [Diagnostic("error", str(exc), exc.file)])
    except (OSError, ValueError, KeyError) as exc:
        message = f"{type(exc).__name__}: {exc}"
        return result(name, resolved, values, ERROR, 1, [Diagnostic("error", message)])
    return result(
        name, resolved, values, outcome.status, outcome.exit_code, outcome.diagnostics, outcome.data, outcome.lines
    )
