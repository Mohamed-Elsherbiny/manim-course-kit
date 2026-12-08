"""Educational tool registry: discover engine and course-declared tools and invoke read-only ones.

Standard library only on import (engine modules load when a tool runs). Every invocation takes an
explicit course root, validates its arguments before anything runs and returns a structured
:class:`ToolResult` whose ``lines`` and ``exit_code`` equal what the equivalent command prints and
returns. In this phase only tools whose effects are exactly ``read`` can be invoked; the other
commands are described (``invocable=False``) so a planner can see what they would do.

    from course_kit.tools import invoke_tool, list_tools

    list_tools("../my_course").names()  # engine tools + course tools from content/tools.json
    result = invoke_tool("../my_course", "narration_status", {"part": "part02"})
    result.status, result.exit_code, result.data["totals"], result.lines
"""

from course_kit.tools.declared import TOOLS_FILE, load_declarations
from course_kit.tools.model import (
    EFFECTS,
    ERROR,
    INVALID_ARGUMENTS,
    OK,
    PROBLEMS,
    READ_ONLY,
    Param,
    ToolCatalog,
    ToolResult,
    ToolSpec,
    UnknownToolError,
)
from course_kit.tools.registry import describe_tool, invoke_tool, list_tools

__all__ = [
    "EFFECTS",
    "ERROR",
    "INVALID_ARGUMENTS",
    "OK",
    "PROBLEMS",
    "READ_ONLY",
    "TOOLS_FILE",
    "Param",
    "ToolCatalog",
    "ToolResult",
    "ToolSpec",
    "UnknownToolError",
    "describe_tool",
    "invoke_tool",
    "list_tools",
    "load_declarations",
]
