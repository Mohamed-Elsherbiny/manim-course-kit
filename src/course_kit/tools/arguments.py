"""Argument validation for tools: names, types, fixed and course-derived choices, defaults.

Course-derived choices (part ids, chapter ids of a part) are read afresh from the course, never
from the registry caches. Nothing runs when an argument is rejected.
"""

from __future__ import annotations

import json
from pathlib import Path

from course_kit import content_schema
from course_kit.authoring.model import Diagnostic
from course_kit.authoring.project import read_course
from course_kit.tools.model import Param, ToolSpec


def check_kind(value: object, kind: str) -> bool:
    if kind == "bool":
        return isinstance(value, bool)
    return content_schema.check_type(value, kind)


class _Course:
    """Part and chapter ids of a course, read on first use."""

    def __init__(self, root: Path):
        self.root = root
        self._parts: list[str] | None = None

    def parts(self) -> list[str]:
        if self._parts is None:
            self._parts = list(read_course(self.root).parts)
        return self._parts

    def chapters(self, part_id: str) -> list[str] | None:
        """Chapter ids listed in the part's lesson.json, or ``None`` when it cannot be read."""
        try:
            lesson = json.loads((self.root / "content" / part_id / "lesson.json").read_text(encoding="utf-8"))
            return [ch["id"] for ch in lesson["chapters"]]
        except (OSError, ValueError, KeyError, TypeError):
            return None


def _error(field: str, message: str, prefix: str) -> Diagnostic:
    return Diagnostic("error", f"{prefix}{message}", field=field)


def validate_arguments(
    spec: ToolSpec, root: Path, arguments: dict, *, field_prefix: str = "arguments", message_prefix: str = ""
) -> tuple[dict, list[Diagnostic]]:
    """Normalized arguments (defaults applied, lists as lists) and the problems found.

    ``field_prefix`` and ``message_prefix`` locate the problems (for course declarations, the entry
    in ``content/tools.json``). The course's part list is read only when a parameter needs it.
    """
    course = _Course(root)
    problems: list[Diagnostic] = []
    known = {p.name for p in spec.parameters}
    for key in arguments:
        if key not in known:
            allowed = ", ".join(sorted(known)) or "none"
            problems.append(
                _error(f"{field_prefix}.{key}", f"unknown argument {key!r} (allowed: {allowed})", message_prefix)
            )
    values: dict = {}
    for p in spec.parameters:
        where = f"{field_prefix}.{p.name}"
        if p.name not in arguments:
            if p.required:
                problems.append(_error(where, f"{p.name}: required", message_prefix))
            elif p.default_from == "first_part":
                parts = course.parts()
                values[p.name] = parts[0] if parts else None
            else:
                values[p.name] = list(p.default) if isinstance(p.default, tuple) else p.default
            continue
        value = arguments[p.name]
        if not check_kind(value, p.kind):
            problems.append(_error(where, f"{p.name}: must be {p.kind} (found {value!r})", message_prefix))
            continue
        problems += _choices(p, value, values, arguments, course, where, message_prefix)
        values[p.name] = list(value) if isinstance(value, list | tuple) else value
    return values, problems


def _choices(
    p: Param, value, values: dict, arguments: dict, course: _Course, where: str, prefix: str
) -> list[Diagnostic]:
    items = list(value) if isinstance(value, list | tuple) else [value]
    if p.choices:
        allowed, what = list(p.choices), "one of"
    elif p.choices_from == "parts":
        allowed, what = course.parts(), "a part of this course:"
    elif p.choices_from == "chapters":
        part = values.get("part", arguments.get("part"))
        if not isinstance(part, str) or part not in course.parts():
            return []  # the part itself is reported (or defaulted) by its own parameter
        allowed = course.chapters(part)
        if allowed is None:
            return []  # an unreadable lesson.json is the tool's error, not an argument error
        what = f"a chapter of {part}:"
    else:
        return []
    bad = [v for v in items if v not in allowed]
    if not bad:
        return []
    shown = ", ".join(repr(v) for v in bad)
    return [_error(where, f"{p.name}: {shown} is not {what} {', '.join(allowed)}".replace(":  ", ": "), prefix)]
