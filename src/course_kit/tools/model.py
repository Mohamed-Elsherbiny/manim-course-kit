"""Types of the educational tool registry (frozen dataclasses; standard library only)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from course_kit.authoring.model import Diagnostic

# Result statuses.
OK = "ok"  # ran; the CLI would exit 0
PROBLEMS = "problems"  # ran and reported problems (the CLI would exit 1)
INVALID_ARGUMENTS = "invalid_arguments"  # arguments rejected before anything ran (the CLI's usage error, 2)
ERROR = "error"  # could not run: not a course, unloadable content, or a tool that cannot be invoked yet

# What running a tool may do. Phase 3 invokes only tools whose effects are exactly ("read",).
EFFECTS = (
    "read",
    "write:content",
    "write:docs",
    "write:build",
    "write:artifacts",
    "subprocess",
    "render",
    "synthesize",
    "network",
    "agent",
    "git",
)
READ_ONLY = ("read",)
KINDS = ("str", "int", "number", "bool", "list[str]")
CHOICES_FROM = ("", "parts", "chapters")  # chapters of the part given in the ``part`` argument
DEFAULTS_FROM = ("", "first_part")


class UnknownToolError(KeyError):
    """No tool of that name in the catalog (engine tools, and the course's declared tools when a root is given)."""

    def __str__(self) -> str:
        return str(self.args[0]) if self.args else ""


@dataclass(frozen=True)
class Param:
    """One argument. ``choices`` are fixed values; ``choices_from`` reads them from the course
    (``parts``, or ``chapters`` of the selected ``part``); ``default_from="first_part"`` defaults to
    the course's first part, as the command line does."""

    name: str
    kind: str
    description: str = ""
    required: bool = False
    default: object = None
    choices: tuple = ()
    choices_from: str = ""
    default_from: str = ""

    def json_schema(self) -> dict:
        types = {"str": "string", "int": "integer", "number": "number", "bool": "boolean"}
        if self.kind == "list[str]":
            schema: dict = {"type": "array", "items": {"type": "string"}}
            if self.choices:
                schema["items"]["enum"] = list(self.choices)
        else:
            schema = {"type": types[self.kind]}
            if self.choices:
                schema["enum"] = list(self.choices)
        if self.description:
            schema["description"] = self.description
        if self.default is not None:
            schema["default"] = list(self.default) if isinstance(self.default, tuple) else self.default
        if self.choices_from:
            schema["x-choices-from"] = self.choices_from
        if self.default_from:
            schema["x-default-from"] = self.default_from
        return schema


@dataclass(frozen=True)
class ToolSpec:
    """A capability callers can discover and (when ``invocable``) run with :func:`invoke_tool`.

    ``source`` is ``engine`` or ``course`` (declared in ``content/tools.json``). A course tool
    ``binds`` an engine tool with fixed ``presets``; its ``parameters`` are the remaining ones.
    ``implementation`` (``module:function`` inside ``course_kit``) is never course code.
    """

    name: str
    title: str
    summary: str
    parameters: tuple[Param, ...] = ()
    effects: tuple[str, ...] = READ_ONLY
    requires: tuple[str, ...] = ()
    cli: str = ""
    implementation: str = ""
    invocable: bool = True
    declarable: bool = False
    note: str = ""
    source: str = "engine"
    binds: str = ""
    presets: dict = field(default_factory=dict)

    def param(self, name: str) -> Param:
        for p in self.parameters:
            if p.name == name:
                return p
        raise KeyError(name)

    def json_schema(self) -> dict:
        """The arguments as a JSON-Schema-style object (for agents and, later, MCP)."""
        return {
            "type": "object",
            "properties": {p.name: p.json_schema() for p in self.parameters},
            "required": [p.name for p in self.parameters if p.required],
            "additionalProperties": False,
        }

    def to_dict(self) -> dict:
        data = {
            "name": self.name,
            "title": self.title,
            "summary": self.summary,
            "source": self.source,
            "invocable": self.invocable,
            "effects": list(self.effects),
            "requires": list(self.requires),
            "cli": self.cli,
            "arguments": self.json_schema(),
        }
        if self.binds:
            data |= {"binds": self.binds, "presets": dict(self.presets)}
        if self.note:
            data["note"] = self.note
        return data


@dataclass(frozen=True)
class ToolCatalog:
    tools: tuple[ToolSpec, ...]
    diagnostics: tuple[Diagnostic, ...] = ()

    def names(self) -> list[str]:
        return [t.name for t in self.tools]

    def get(self, name: str) -> ToolSpec:
        for t in self.tools:
            if t.name == name:
                return t
        raise UnknownToolError(f"no tool {name!r} (available: {', '.join(self.names())})")


def _diagnostic_dict(d: Diagnostic) -> dict:
    data = {"severity": d.severity, "message": d.message}
    for key in ("file", "part_id", "chapter_id", "field"):
        if getattr(d, key):
            data[key] = getattr(d, key)
    return data


@dataclass(frozen=True)
class ToolResult:
    """The outcome of one invocation. ``lines`` is what the equivalent command prints for the same
    course and arguments, ``exit_code`` what it returns; ``data`` is JSON-serializable, with paths
    relative to the course root."""

    tool: str
    root: Path | None
    arguments: dict
    status: str
    exit_code: int
    data: dict = field(default_factory=dict)
    diagnostics: tuple[Diagnostic, ...] = ()
    lines: tuple[str, ...] = ()
    duration_s: float = 0.0

    @property
    def ok(self) -> bool:
        return self.status == OK

    def to_dict(self) -> dict:
        return {
            "tool": self.tool,
            "root": str(self.root) if self.root else None,
            "arguments": self.arguments,
            "status": self.status,
            "exit_code": self.exit_code,
            "data": self.data,
            "diagnostics": [_diagnostic_dict(d) for d in self.diagnostics],
            "lines": list(self.lines),
            "duration_s": round(self.duration_s, 3),
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False)
