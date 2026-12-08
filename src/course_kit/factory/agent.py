"""Agents that carry out one factory step: the Copilot CLI (headless), any agent program given as a
command template (``CommandAgent``), or a scripted fake for tests (``make_agent`` picks a backend).

The prompt of a step is written to ``build/factory/prompts/<step>.md`` and the agent is told to
read it, so prompts of any length work on every platform. Each run leaves a transcript
(``build/factory/logs/<step>.md``) and usage statistics (``build/factory/usage/<step>.json``).
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

FACTORY_DIR = Path("build") / "factory"
# The agent may edit files and run commands in the course, but must never publish or rewrite history.
DENIED_TOOLS = (
    "shell(git push)",
    "shell(git reset)",
    "shell(git rebase)",
    "shell(git clean)",
    "shell(git checkout)",
    "shell(git restore)",
    "shell(git remote)",
    "shell(git filter-branch)",
)


@dataclass
class AgentResult:
    ok: bool
    summary: str
    seconds: float
    premium_requests: float = 0.0


class Agent(Protocol):
    name: str

    def run(self, step_id: str, prompt_file: Path, course: Path) -> AgentResult: ...


IGNORED_DIRS = {".git", ".venv", "build", "__pycache__", ".pytest_cache", ".ruff_cache", "sources", "media"}


def recent_changes(course: Path, since: float) -> list[str]:
    """Course files modified after ``since``, newest first (factory, caches and sources excluded)."""
    found: list[tuple[float, str]] = []
    for directory, dirs, files in os.walk(course):
        dirs[:] = [d for d in dirs if d not in IGNORED_DIRS]
        for name in files:
            path = Path(directory) / name
            try:
                mtime = path.stat().st_mtime
            except OSError:
                continue
            if mtime > since:
                found.append((mtime, path.relative_to(course).as_posix()))
    return [p for _, p in sorted(found, reverse=True)]


def _slug(step_id: str) -> str:
    return step_id.replace(":", "_").replace("/", "_")


TASK = "Read the file {rel} and carry out the task it describes, completely and autonomously."


class ProcessAgent:
    """Runs an agent program in the course folder and waits for it, reporting progress.

    Output goes to a file, not a pipe, so a background process left by the agent cannot hang the
    wait. Subclasses give the argument vector (:meth:`command`) and may read usage afterwards.
    """

    name = "process"

    def __init__(
        self,
        model: str | None = None,
        timeout_s: float = 3600,
        heartbeat_s: float = 30,
        progress: Callable[[str], None] = lambda m: print(m, flush=True),
    ):
        self.model, self.timeout_s = model, timeout_s
        self.heartbeat_s, self.progress = heartbeat_s, progress

    def available(self) -> str | None:
        return None

    def command(self, prompt_file: Path, course: Path, log: Path, usage: Path) -> list[str]:
        raise NotImplementedError

    def premium_requests(self, usage: Path) -> float:
        return 0.0

    def explain_failure(self, output: str) -> str:
        return output

    def run(self, step_id: str, prompt_file: Path, course: Path) -> AgentResult:
        logs, usage_dir = course / FACTORY_DIR / "logs", course / FACTORY_DIR / "usage"
        logs.mkdir(parents=True, exist_ok=True)
        usage_dir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        log, usage = logs / f"{_slug(step_id)}-{stamp}.md", usage_dir / f"{_slug(step_id)}-{stamp}.json"
        out_path = logs / f"{_slug(step_id)}-{stamp}.out.txt"
        t0 = time.time()
        since = time.time()
        with out_path.open("w", encoding="utf-8", errors="replace") as out_file:
            try:
                proc = subprocess.Popen(
                    self.command(prompt_file, course, log, usage),
                    cwd=course,
                    stdout=out_file,
                    stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL,
                )
            except OSError as exc:
                return AgentResult(False, f"the agent could not be started: {exc}", time.time() - t0)
            timed_out = False
            while True:
                try:
                    proc.wait(timeout=self.heartbeat_s)
                    break
                except subprocess.TimeoutExpired:
                    elapsed = time.time() - t0
                    if elapsed > self.timeout_s:
                        proc.kill()
                        proc.wait()
                        timed_out = True
                        break
                    changed = recent_changes(course, since)
                    since = time.time()
                    activity = f"editing {', '.join(changed[:3])}" if changed else "reading and thinking"
                    self.progress(f"  ... {elapsed / 60:.1f} min, agent {activity}")
        out = out_path.read_text(encoding="utf-8", errors="replace")
        ok = proc.returncode == 0 and not timed_out
        if timed_out:
            out = f"agent timed out after {self.timeout_s / 60:.0f} min\n{out}"
        if not ok:
            out = self.explain_failure(out)
        return AgentResult(ok, out.strip()[-3000:], time.time() - t0, self.premium_requests(usage))


class CopilotAgent(ProcessAgent):
    """Runs ``copilot -p`` in the course folder with every tool allowed except the denied git commands."""

    name = "copilot"

    def __init__(
        self,
        model: str | None = None,
        timeout_s: float = 3600,
        executable: str = "copilot",
        heartbeat_s: float = 30,
        progress: Callable[[str], None] = lambda m: print(m, flush=True),
    ):
        super().__init__(model, timeout_s, heartbeat_s, progress)
        self.executable = executable

    def available(self) -> str | None:
        """Problem description, or None when the CLI can be used."""
        if not shutil.which(self.executable):
            return "the GitHub Copilot CLI ('copilot') is not on PATH; install it (winget install GitHub.Copilot)"
        return None

    def command(self, prompt_file: Path, course: Path, log: Path, usage: Path) -> list[str]:
        rel = prompt_file.relative_to(course).as_posix()
        cmd = [
            shutil.which(self.executable) or self.executable,
            "-p",
            TASK.format(rel=rel),
            "--silent",
            "--no-ask-user",
            "--allow-all-tools",
            "--trust-folder",
            "--no-auto-update",
            "--share",
            str(log),
            "--usage-output-file",
            str(usage),
        ]
        for rule in DENIED_TOOLS:
            cmd += ["--deny-tool", rule]
        if self.model:
            cmd += ["--model", self.model]
        return cmd

    def premium_requests(self, usage: Path) -> float:
        if not usage.exists():
            return 0.0
        try:
            return float(json.loads(usage.read_text(encoding="utf-8")).get("totalPremiumRequestCost", 0))
        except (ValueError, TypeError):
            return 0.0

    def explain_failure(self, output: str) -> str:
        if "No authentication information" in output:
            return "the Copilot CLI is not logged in: run 'copilot login' once, then resume\n" + output
        return output


PLACEHOLDERS = ("{prompt}", "{prompt_rel}", "{task}", "{course}", "{model}", "{log}")


def split_command(template: str) -> list[str]:
    """Split a command template into arguments (a JSON list, or words with "quoted" parts).

    Backslashes are kept as they are, so Windows paths work unquoted."""
    template = template.strip()
    if template.startswith("["):
        value = json.loads(template)
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise ValueError("a JSON command must be a list of strings")
        return value
    words = shlex.split(template, posix=False)
    return [w[1:-1] if len(w) >= 2 and w[0] == w[-1] and w[0] in "\"'" else w for w in words]


class CommandAgent(ProcessAgent):
    """Runs any agent program given as a command template, in the course folder.

    The template is split into arguments (never run through a shell) and each argument may hold
    the placeholders ``{prompt}`` (absolute path of the prompt file), ``{prompt_rel}`` (relative to
    the course), ``{task}`` (the sentence "Read the file ... and carry out the task ..."),
    ``{course}``, ``{model}`` and ``{log}`` (a transcript path the program may write). Example, with
    an agent CLI that runs an open-source model locally::

        aider --yes-always --model {model} --message-file {prompt}

    The program must edit the files of the course itself and exit 0 when it is done. Unlike the
    Copilot backend, no tool is denied: the prompt asks the agent not to commit or push, and the
    factory's checks and the reviewed change sets of Course Studio still apply.
    """

    name = "command"

    def __init__(
        self,
        template: str,
        model: str | None = None,
        timeout_s: float = 3600,
        heartbeat_s: float = 30,
        progress: Callable[[str], None] = lambda m: print(m, flush=True),
    ):
        super().__init__(model, timeout_s, heartbeat_s, progress)
        self.template = template or ""

    def _words(self) -> list[str]:
        return split_command(self.template)

    def available(self) -> str | None:
        if not self.template.strip():
            return "the command agent needs a command template (--agent-command)"
        try:
            words = self._words()
        except ValueError as exc:
            return f"the agent command cannot be read: {exc}"
        if not words:
            return "the agent command is empty"
        if not any(p in w for w in words for p in ("{prompt}", "{prompt_rel}", "{task}")):
            return "the agent command must pass the task: use {prompt}, {prompt_rel} or {task}"
        if any("{model}" in w for w in words) and not self.model:
            return "the agent command uses {model}: choose a model (--model)"
        program = words[0]
        if not (shutil.which(program) or Path(program).is_file()):
            return f"the agent program {program!r} is not on PATH"
        return None

    def command(self, prompt_file: Path, course: Path, log: Path, usage: Path) -> list[str]:
        rel = prompt_file.relative_to(course).as_posix()
        values = {
            "{prompt}": str(prompt_file),
            "{prompt_rel}": rel,
            "{task}": TASK.format(rel=rel),
            "{course}": str(course),
            "{model}": self.model or "",
            "{log}": str(log),
        }
        words = []
        for word in self._words():
            for key, value in values.items():
                word = word.replace(key, value)
            words.append(word)
        words[0] = shutil.which(words[0]) or words[0]
        return words


AGENTS = ("copilot", "command")


def make_agent(
    name: str | None = None,
    *,
    model: str | None = None,
    command: str | None = None,
    timeout_s: float = 3600,
    progress: Callable[[str], None] | None = None,
) -> ProcessAgent:
    """The agent backend ``name`` (``copilot`` by default, or ``command`` with a command template)."""
    kwargs = {"timeout_s": timeout_s, **({"progress": progress} if progress else {})}
    name = name or "copilot"
    if name == "copilot":
        return CopilotAgent(model=model or None, **kwargs)
    if name == "command":
        return CommandAgent(command or "", model=model or None, **kwargs)
    raise ValueError(f"unknown agent {name!r} (available: {', '.join(AGENTS)})")


class ScriptedAgent:
    """Test double: ``script(step_id, prompt_text, course)`` edits the course like an agent would."""

    name = "scripted"

    def __init__(self, script: Callable[[str, str, Path], str | None]):
        self.script = script
        self.calls: list[str] = []

    def run(self, step_id: str, prompt_file: Path, course: Path) -> AgentResult:
        self.calls.append(step_id)
        t0 = time.time()
        try:
            summary = self.script(step_id, prompt_file.read_text(encoding="utf-8"), course) or "done"
            return AgentResult(True, summary, time.time() - t0)
        except Exception as exc:  # noqa: BLE001
            return AgentResult(False, f"{type(exc).__name__}: {exc}", time.time() - t0)
