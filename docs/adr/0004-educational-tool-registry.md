# ADR 0004: Educational tool registry (read-only tools, described commands, declarative course tools)

Status: accepted for Phase 3 (awaiting review) · 2026-12-07

## Context

The course agent (Phase 4) and Course Studio (Phase 6) need to discover what they can do on a course,
pass validated arguments and receive structured results, instead of scraping command output. The
engine's capabilities exist only as command handlers with an implicit course root and printed
output. Most commands write files, render, synthesize speech or run the Copilot agent; executing
those needs approvals, limits and resumable jobs, which belong to Phase 4. Courses also need a way to
name course-specific checks (for example, "audio of the instructor-recorded part") without the
engine knowing their subject.

## Decision

1. **A registry package, `course_kit.tools`** (standard library on import, like `authoring`).
   - `list_tools(root=None)` and `describe_tool(name, root=None)` discover tools.
   - `invoke_tool(root, name, arguments)` runs one, with an explicit root at every call.
   - Results are frozen `ToolResult`s: a `status` (`ok`, `problems`, `invalid_arguments`, `error`),
     the command's `exit_code`, JSON-serializable `data`, `diagnostics` (the `authoring.Diagnostic`
     type), and `lines`.
   - Misuse raises (`TypeError`, `UnknownToolError`); course-level problems are results.
2. **Specs carry effects.** Every `ToolSpec` declares its `effects` (`read`, `write:content`,
   `write:docs`, `write:build`, `write:artifacts`, `subprocess`, `render`, `synthesize`, `network`,
   `agent`, `git`) and the extras it `requires`. Only tools whose effects are exactly `("read",)` are
   invoked in Phase 3. Every other command has a non-invocable descriptor, so a planner can reason
   about what it would do; invoking one returns `error` and runs nothing.
3. **Two invocable tools: `validate` and `narration_status`.** They are the read-only course
   capabilities that need no optional stack. Together they show what a change would require
   (content problems, then the cue audio state before any synthesis decision). `narrate lexicon` is
   described but not wrapped yet.
4. **Byte parity with the command line.** For the same course and arguments, `lines` and `exit_code`
   equal what the command prints and returns, including its quirks:
   - the default part of `narrate status` is the first part;
   - an unspeakable cue makes the command crash after the lines printed so far; the tool returns
     `error` with exactly those lines and exit code 1.

   The wrappers reuse the engine. `validate` calls `authoring.validate_project`. `narrate status` was
   split into root-explicit helpers (`_status_rows`, `_status_line`, `_status_footer`) that the
   command and the tool share; the command still prints line by line. Tests pinned the command's
   output before the refactor.
5. **Arguments are validated before anything runs:** unknown keys, types (`content_schema.check_type`
   plus `bool`), fixed choices, and course-derived choices (part ids; chapter ids of the selected
   part), read afresh from the course. Rejections return `invalid_arguments` with exit code 2
   (argparse's code). `ToolSpec.json_schema()` describes the arguments for agents and, later, MCP.
6. **Course-declared tools in an optional `content/tools.json` (`format: 1`).**
   - A declaration binds a declarable engine tool (`uses`) with fixed `arguments` (validated like an
     invocation; callers cannot override them) and may set `title` and `summary`.
   - Names match `course_[a-z0-9_]{1,40}`, so they can never shadow engine tools.
   - Declarations never run course code. An `implementation` of kind `python` is recognized and
     rejected as "not supported before Phase 4": running course code needs the course environment,
     a subprocess and approvals.
   - Unknown keys are errors, because a binding must be exact. Invalid declarations are left out
     and reported; every declaration of a duplicated name is left out, so no name is ambiguous.
   - `course-kit validate` reports the file's problems only when it exists (additive). The file's
     fields are described in `content_schema` like the other content files.
7. **A thin command, `course-kit tools list|describe|run [--json]`**, with the implicit root of the
   other course commands. `run` prints what the wrapped command prints and exits with its code, so
   the Phase 4 agent can call tools from a shell.

## Consequences

- Agents and Studio get one discoverable, typed interface with effects, and nothing that writes can
  be invoked through it yet.
- Wrapping another command needs a root-explicit engine function, a pinned output test first, and a
  spec. Commands that write need the Phase 4 approval model before they become invocable.
- The parity rule keeps command-line quirks visible instead of fixing them silently. Changing a
  quirk is a deliberate change to both the command and the tool.
- `narrate_cli` gained private helpers; the command's output, arguments and exit codes are unchanged
  (pinned by `tests/test_tools.py`).
- New command lines: `course-kit tools ...`. No existing command, content file, media path or
  template file changes, and courses without `content/tools.json` see no difference.
