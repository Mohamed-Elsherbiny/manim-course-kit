"""Operations a plan can run besides catalog tools (agent requests, the factory's next chapter).

Each :class:`Operation` declares its effects (hence the approvals it needs), checks its arguments before
a plan is built, and runs in the job worker. Implementations live in
:mod:`course_kit.orchestration.assistant` and are imported only when a step runs.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Operation:
    name: str
    title: str
    effects: tuple[str, ...]
    implementation: str  # module:function (run), inside course_kit
    checker: str  # module:function (check)

    def _load(self, path: str) -> Callable:
        module, _, function = path.partition(":")
        return getattr(importlib.import_module(module), function)

    def check(self, root: Path, arguments: dict) -> list[str]:
        return self._load(self.checker)(root, arguments)

    def run(self, ctx) -> dict:
        return self._load(self.implementation)(ctx)


_A = "course_kit.orchestration.assistant"
_AGENT = ("agent", "network", "subprocess")
OPERATIONS: dict[str, Operation] = {
    op.name: op
    for op in (
        Operation("agent_revision", "Revise a lesson with the agent (in a separate worktree)", _AGENT,
                  f"{_A}:run_revision", f"{_A}:check_revision"),
        Operation("agent_cue_rewrite", "Rewrite a narration cue with the agent", _AGENT,
                  f"{_A}:run_cue_rewrite", f"{_A}:check_cue_rewrite"),
        Operation("agent_explain", "Explain validation problems and propose fixes", _AGENT,
                  f"{_A}:run_explain", f"{_A}:check_explain"),
        Operation("agent_strategy", "Convert a part to another pedagogical strategy with the agent", _AGENT,
                  f"{_A}:run_strategy", f"{_A}:check_strategy"),
        Operation("factory_next_chapter", "Build the next outline chapter with the factory",
                  ("agent", "network", "subprocess", "write:content", "render", "write:artifacts", "git"),
                  f"{_A}:run_next_chapter", f"{_A}:check_next_chapter"),
    )
}  # fmt: skip
