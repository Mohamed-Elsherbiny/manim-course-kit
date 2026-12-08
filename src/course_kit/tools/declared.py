"""Course-declared tools: ``content/tools.json`` binds engine tools with fixed arguments.

    {"format": 1,
     "tools": [{"name": "course_part2_audio", "title": "...", "summary": "...",
                "uses": "narration_status", "arguments": {"part": "part02"}}]}

A declaration never runs course code: ``uses`` must name a declarable engine tool, and its
``arguments`` are validated like any invocation and fixed (callers cannot override them). A Python
``implementation`` is recognized but rejected until Phase 4. Invalid declarations are left out and
reported; every declaration of a duplicated name is left out, so no name is ambiguous.
"""

from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path

from course_kit.authoring.model import Diagnostic
from course_kit.tools import builtin
from course_kit.tools.arguments import validate_arguments
from course_kit.tools.model import ToolSpec

TOOLS_FILE = "content/tools.json"
FORMAT = 1
NAME = re.compile(r"^course_[a-z0-9_]{1,40}$")
KEYS = ("name", "title", "summary", "uses", "arguments", "implementation")
IMPLEMENTATION_KINDS = ("python",)  # recognized; supported from Phase 4 (needs the course environment and approvals)


def _problem(message: str, field: str = "") -> Diagnostic:
    return Diagnostic("error", f"{TOOLS_FILE}: {message}", TOOLS_FILE, field=field)


def load_declarations(root: Path) -> tuple[tuple[ToolSpec, ...], tuple[Diagnostic, ...]]:
    """The valid declared tools of the course at ``root`` and the problems of the others (fresh read)."""
    path = root / TOOLS_FILE
    if not path.exists():
        return (), ()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return (), (_problem(f"cannot be read as JSON ({exc})"),)
    if not isinstance(data, dict):
        return (), (_problem("must be a JSON object with 'format' and 'tools'"),)
    problems = [
        _problem(f"unknown key {k!r} (allowed: format, tools)", k) for k in data if k not in ("format", "tools")
    ]
    fmt = data.get("format")
    if fmt != FORMAT or isinstance(fmt, bool):
        return (), (*problems, _problem(f"'format' must be {FORMAT} (found {fmt!r})", "format"))
    entries = data.get("tools")
    if not isinstance(entries, list):
        return (), (*problems, _problem(f"'tools' must be a list (found {entries!r})", "tools"))

    engine = {t.name: t for t in builtin.ENGINE_TOOLS}
    candidates: list[tuple[int, ToolSpec]] = []
    names: dict[str, list[int]] = {}
    for i, entry in enumerate(entries):
        spec, found = _declaration(root, i, entry, engine)
        problems += found
        name = entry.get("name") if isinstance(entry, dict) else None
        if isinstance(name, str) and NAME.match(name):
            names.setdefault(name, []).append(i)
        if spec is not None:
            candidates.append((i, spec))
    duplicates = {n: idx for n, idx in names.items() if len(idx) > 1}
    for name, indexes in sorted(duplicates.items()):
        listed = ", ".join(f"tools[{i}]" for i in indexes)
        for i in indexes:
            problems.append(
                _problem(
                    f"tools[{i}]: name {name!r} is declared {len(indexes)} times ({listed}); "
                    "none of them is registered",
                    f"tools.{i}.name",
                )
            )
    tools = tuple(spec for _, spec in candidates if spec.name not in duplicates)
    return tools, tuple(problems)


def _declaration(root: Path, i: int, entry, engine: dict[str, ToolSpec]) -> tuple[ToolSpec | None, list[Diagnostic]]:
    where, field = f"tools[{i}]", f"tools.{i}"
    if not isinstance(entry, dict):
        return None, [_problem(f"{where}: must be an object (found {entry!r})", field)]
    problems = [
        _problem(f"{where}: unknown key {k!r} (allowed: {', '.join(KEYS)})", f"{field}.{k}")
        for k in entry
        if k not in KEYS
    ]
    name = entry.get("name")
    if not isinstance(name, str) or not NAME.match(name):
        problems.append(
            _problem(f"{where}: 'name' must match course_[a-z0-9_]{{1,40}} (found {name!r})", f"{field}.name")
        )
    else:
        where = f"{where} ({name})"
    for key in ("title", "summary"):
        if key in entry and (not isinstance(entry[key], str) or not entry[key].strip()):
            problems.append(_problem(f"{where}: {key!r} must be a non-empty string", f"{field}.{key}"))
    if "implementation" in entry:
        impl = entry["implementation"]
        kind = impl.get("kind") if isinstance(impl, dict) else None
        if kind in IMPLEMENTATION_KINDS:
            problems.append(
                _problem(
                    f"{where}: implementation kind {kind!r} (course code) is not supported before "
                    "Phase 4; bind an engine tool with 'uses'",
                    f"{field}.implementation",
                )
            )
        else:
            problems.append(
                _problem(
                    f"{where}: 'implementation' must be an object with kind "
                    f"{', '.join(IMPLEMENTATION_KINDS)} (found {impl!r})",
                    f"{field}.implementation",
                )
            )
        return None, problems
    uses = entry.get("uses")
    bound = engine.get(uses) if isinstance(uses, str) else None
    if bound is None:
        declarable = ", ".join(t.name for t in engine.values() if t.declarable)
        problems.append(
            _problem(f"{where}: 'uses' must name an engine tool ({declarable}) (found {uses!r})", f"{field}.uses")
        )
        return None, problems
    if not bound.declarable:
        problems.append(
            _problem(
                f"{where}: engine tool {uses!r} cannot be bound by a course in this version "
                f"({bound.note or 'not declarable'})",
                f"{field}.uses",
            )
        )
        return None, problems
    presets = entry.get("arguments", {})
    if not isinstance(presets, dict):
        problems.append(_problem(f"{where}: 'arguments' must be an object (found {presets!r})", f"{field}.arguments"))
        return None, problems
    _, found = validate_arguments(
        bound, root, presets, field_prefix=f"{field}.arguments", message_prefix=f"{TOOLS_FILE}: {where}: arguments: "
    )
    problems += [replace(d, file=TOOLS_FILE) for d in found]
    if problems:
        return None, problems
    spec = replace(
        bound,
        name=name,
        title=entry.get("title", bound.title),
        summary=entry.get("summary", bound.summary),
        parameters=tuple(p for p in bound.parameters if p.name not in presets),
        cli=f"course-kit tools run {name}",
        declarable=False,
        source="course",
        binds=bound.name,
        presets=dict(presets),
    )
    return spec, []


def declaration_problems(root: Path) -> tuple[Diagnostic, ...]:
    """Problems of ``content/tools.json`` (empty when the file is absent), for ``course-kit validate``."""
    return load_declarations(root)[1]
