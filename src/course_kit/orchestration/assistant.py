"""Assistant operations: agent requests prepared in a worktree, and the factory's next chapter.

Each ``run_*`` function runs inside the job worker (:mod:`course_kit.orchestration.worker`) and reuses
the factory's agent step: the prompt (``factory/prompts/studio_*.md`` inside ``common.md``), the
agent call, and the deterministic checks with a bounded number of fix rounds. Revision and
explanation produce a :class:`~course_kit.orchestration.changes.ChangeSet` (``changeset.json`` in the
job folder) that a reviewer applies with :func:`apply_job_changes` or drops with
:func:`discard_job_changes`. A cue rewrite produces a text that the reviewer turns into an ordinary
cue proposal (:func:`course_kit.authoring.preview_cue_text`). The factory's next chapter works in
the course itself, with the factory's commits, as ``course-kit build --limit 1`` does.

``AGENT_FACTORY``, ``GATE_FACTORY`` and ``MEDIA_FACTORY`` select the agent, the checks and the media
runner; tests replace them with a scripted agent and fakes.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from course_kit.orchestration.changes import (
    ChangeSet,
    apply_changeset,
    collect_changes,
    load_changeset,
    save_changeset,
)
from course_kit.orchestration.workspace import (
    agent_environment,
    check_repository,
    create_workspace,
    remove_workspace,
    snapshot,
)


def _make_agent(arguments: dict):
    """The agent backend chosen in the operation's arguments (``agent``, ``model``, ``agent_command``)."""
    from course_kit.factory.agent import make_agent

    return make_agent(
        arguments.get("agent") or "copilot",
        model=arguments.get("model") or None,
        command=arguments.get("agent_command") or None,
    )


AGENT_FACTORY: Callable[[dict], object] = _make_agent
AGENT_KEYS = ("agent", "agent_command", "model")
GATE_FACTORY: Callable[[], Callable[[Path], list[str]]] | None = None
MEDIA_FACTORY: Callable[[Path], object] | None = None


def _gate() -> Callable[[Path], list[str]]:
    if GATE_FACTORY is not None:
        return GATE_FACTORY()
    from course_kit.factory.pipeline import default_gate

    return default_gate


def revision_scope(part_id: str) -> tuple[str, ...]:
    return (
        f"content/{part_id}/*",
        f"animations/{part_id}.py",
        "animations/common.py",
        "src/*",
        "tests/*",
        "docs/*",
        "scripts/*",
        "data/*",
    )


EXPLAIN_SCOPE = ("content/*", "animations/*", "src/*", "tests/*", "docs/*", "scripts/*", "data/*")


# --------------------------------------------------------------------------- checks before planning


def _unknown(arguments: dict, allowed: tuple[str, ...]) -> list[str]:
    return [f"unknown argument {k!r} (allowed: {', '.join(allowed)})" for k in arguments if k not in allowed]


def _text(arguments: dict, key: str) -> list[str]:
    value = arguments.get(key)
    return [] if isinstance(value, str) and value.strip() else [f"{key}: a non-empty text is required"]


def _chapter(root: Path, chapter_id: object) -> list[str]:
    from course_kit.authoring import list_lessons

    if not isinstance(chapter_id, str):
        return ["chapter_id: a chapter id is required"]
    try:
        ids = [lesson.chapter_id for lesson in list_lessons(root)]
    except Exception as exc:
        return [f"the course cannot be read: {exc}"]
    return [] if chapter_id in ids else [f"chapter_id: no chapter {chapter_id!r} in this course"]


def _agent_available(arguments: dict) -> list[str]:
    for key in AGENT_KEYS:
        if key in arguments and arguments[key] is not None and not isinstance(arguments[key], str):
            return [f"{key}: must be a string"]
    try:
        agent = AGENT_FACTORY(arguments)
    except ValueError as exc:
        return [str(exc)]
    problem = getattr(agent, "available", lambda: None)()
    return [problem] if problem else []


def _environment(root: Path) -> list[str]:
    if GATE_FACTORY is not None:
        return []
    from course_kit.orchestration.commands import has_own_environment

    if not has_own_environment(root):
        return ["the course has no environment of its own (pyproject.toml and uv.lock) to run its checks in"]
    if not (root / ".venv").is_dir():
        return ["the course environment is not installed: run 'uv sync --all-groups' in the course first"]
    return []


def _workspace_checks(root: Path, arguments: dict) -> list[str]:
    repo = check_repository(root)
    return ([repo] if repo else []) + _environment(root) + _agent_available(arguments)


def check_revision(root: Path, arguments: dict) -> list[str]:
    found = _unknown(arguments, ("chapter_id", "request", *AGENT_KEYS))
    found += _chapter(root, arguments.get("chapter_id")) + _text(arguments, "request")
    return found or _workspace_checks(root, arguments)


def check_cue_rewrite(root: Path, arguments: dict) -> list[str]:
    from course_kit.authoring import inspect_lesson

    found = _unknown(arguments, ("chapter_id", "cue", "instruction", *AGENT_KEYS))
    found += _chapter(root, arguments.get("chapter_id")) + _text(arguments, "instruction")
    if not found:
        cues = [c.cue for c in inspect_lesson(root, arguments["chapter_id"]).narration]
        if arguments.get("cue") not in cues:
            found.append(f"cue: {arguments.get('cue')!r} is not a cue of {arguments['chapter_id']} ({', '.join(cues)})")
    if found:
        return found
    repo = check_repository(root)
    return ([repo] if repo else []) + _agent_available(arguments)


def check_explain(root: Path, arguments: dict) -> list[str]:
    found = _unknown(arguments, ("chapter_id", *AGENT_KEYS))
    if arguments.get("chapter_id") is not None:
        found += _chapter(root, arguments["chapter_id"])
    return found or _workspace_checks(root, arguments)


def check_strategy(root: Path, arguments: dict) -> list[str]:
    from course_kit.authoring import inspect_course
    from course_kit.content_schema import STRATEGIES

    found = _unknown(arguments, ("part_id", "strategy", "request", *AGENT_KEYS))
    if "request" in arguments and not isinstance(arguments["request"], str):
        found.append("request: must be a text")
    if arguments.get("strategy") not in STRATEGIES:
        found.append(f"strategy: one of {', '.join(STRATEGIES)} is required")
    if found:
        return found
    parts = {p.part_id: p for p in inspect_course(root).parts}
    part = parts.get(arguments.get("part_id"))
    if part is None:
        return [f"part_id: no part {arguments.get('part_id')!r} in this course ({', '.join(parts)})"]
    if part.error:
        return [f"part {part.part_id} cannot be loaded: {part.error}"]
    if part.strategy == arguments["strategy"]:
        return [f"part {part.part_id} already uses the strategy {part.strategy}"]
    return _workspace_checks(root, arguments)


def check_next_chapter(root: Path, arguments: dict) -> list[str]:
    from course_kit.factory.pipeline import OUTLINE_FILE, Media, State

    found = _unknown(arguments, ("media", "narration", *AGENT_KEYS))
    for key in ("media", "narration"):
        if key in arguments and not isinstance(arguments[key], bool):
            found.append(f"{key}: must be true or false")
    if found:
        return found
    if not (root / OUTLINE_FILE).is_file():
        return [f"{OUTLINE_FILE.as_posix()} is missing: the factory builds chapters from the outline"]
    outline = json.loads((root / OUTLINE_FILE).read_text(encoding="utf-8"))
    state = State(root)
    pending = [
        ch["id"]
        for part in outline.get("parts", [])
        for ch in part.get("chapters", [])
        if not state.done(f"chapter:{part['id']}:{ch['id']}")
    ]
    if not pending:
        return ["every chapter of the outline is built"]
    repo = check_repository(root)
    found = ([repo] if repo else []) + _agent_available(arguments)
    if _media_setting(root, arguments) and MEDIA_FACTORY is None:
        missing = Media(root).missing_tools()
        if missing:
            found.append(f"{', '.join(missing)} not found on PATH: install LaTeX, or plan without media")
    return found


def _media_setting(root: Path, arguments: dict) -> bool:
    from course_kit.factory.pipeline import State

    if "media" in arguments:
        return arguments["media"]
    stored = State(root).config.get("media")
    return True if stored is None else bool(stored)


# --------------------------------------------------------------------------- running


def _record_workspace(ctx, ws) -> None:
    from course_kit.orchestration.jobs import write_json

    write_json(ctx.folder / "workspace.json", {"path": str(ws.path), "base_commit": ws.base_commit})


def _factory(ctx, course: Path, gate, *, max_fix_rounds: int | None = None):
    from course_kit.factory.pipeline import Factory, Settings

    rounds = ctx.limits.max_fix_rounds if max_fix_rounds is None else max_fix_rounds
    rounds = max(0, min(rounds, ctx.limits.max_agent_calls - 1))
    settings = Settings(media=False, narration=False, review_frames=False, max_fix_rounds=rounds, commit=False)
    agent = AGENT_FACTORY(ctx.arguments)
    if hasattr(agent, "progress"):
        agent.progress = ctx.log
    return Factory(course, agent, settings, gate=gate, log=ctx.log)


def _guards(root: Path, before: dict, engine: Path | None, engine_before: dict | None) -> tuple[str, ...]:
    problems = []
    after = snapshot(root)
    for rel in sorted(set(before) | set(after)):
        if before.get(rel) != after.get(rel):
            problems.append(f"a course file changed outside the agent's worktree while it ran: {rel}")
    if engine is not None and engine_before is not None:
        engine_after = snapshot(engine)
        for rel in sorted(set(engine_before) | set(engine_after)):
            if engine_before.get(rel) != engine_after.get(rel):
                problems.append(f"the shared engine changed while the agent ran: {rel}")
    return tuple(problems)


def _engine(root: Path) -> tuple[Path | None, dict | None]:
    from course_kit.authoring import inspect_project

    path = inspect_project(root).environment.engine_path
    if path is None or not path.is_dir():
        return None, None
    return path, snapshot(path)


def _diagnostic_lines(root: Path, chapter_id: str | None = None) -> str:
    from course_kit.authoring import validate_project

    diagnostics = [
        d for d in validate_project(root).diagnostics if chapter_id is None or d.chapter_id in ("", chapter_id)
    ]
    return "\n".join(f"- {d.message}" for d in diagnostics) or "- none"


def _agent_in_workspace(
    ctx, template: str, title: str, gate, scope, context: dict, on_workspace=None
) -> tuple[object, str, str]:
    """Create the worktree, run the agent step in it; returns (workspace, summary, failure)."""
    from course_kit.factory.pipeline import StepFailed

    ws = create_workspace(ctx.root, ctx.job_id)
    _record_workspace(ctx, ws)
    if on_workspace:
        on_workspace(ws)
    ctx.log(f"worktree: {ws.path} (base {ws.base_commit[:10]})")
    summary, failure = "", ""
    step = f"studio:{ctx.job_id}"
    with agent_environment(ctx.root, ws.path):
        factory = _factory(ctx, ws.path, gate)
        try:
            factory.agent_step(step, title, template, scope=", ".join(f"`{s}`" for s in scope), **context)
            summary = factory.state.steps.get(step, {}).get("summary", "")
        except StepFailed as exc:
            failure = str(exc)
    return ws, summary, failure


def run_revision(ctx) -> dict:
    from course_kit.authoring import inspect_lesson

    root, args = ctx.root, ctx.arguments
    lesson = inspect_lesson(root, args["chapter_id"])
    scope = revision_scope(lesson.part_id)
    engine, engine_before = _engine(root)
    context = {
        "request": args["request"],
        "chapter_id": lesson.chapter_id,
        "chapter_title": lesson.title,
        "part_id": lesson.part_id,
        "objective": lesson.objective,
        "scene_class": lesson.scene_class,
        "activity_id": lesson.activity_id,
        "sources": ", ".join(f"`{s.ref}`" for s in lesson.sources) or "none",
        "diagnostics": _diagnostic_lines(root, lesson.chapter_id),
        "strategy_note": _strategy_note(lesson.strategy),
    }
    ws, summary, failure = _agent_in_workspace(
        ctx, "studio_revise", f"revise {lesson.chapter_id}", _gate(), scope, context
    )
    if failure and "the agent failed" in failure:
        remove_workspace(root, ws.path)
        return {"ok": False, "message": failure}
    return _changeset_result(ctx, ws, scope, summary, failure, engine, engine_before)


def _strategy_note(strategy_id: str) -> str:
    from course_kit.content_schema import strategy

    spec = strategy(strategy_id)
    fields = ", ".join(f"`{f}`" for f in (*spec.chapter_fields, *spec.part_fields)) or "none"
    return (
        f"The part uses the pedagogical strategy `{spec.id}` ({spec.name}); keep the fields it needs "
        f"complete and consistent with your change ({fields})."
    )


def _changeset_result(ctx, ws, scope, summary: str, failure: str, engine, engine_before) -> dict:
    cs = collect_changes(
        ws, scope=scope, checks=(failure,) if failure else (), summary=summary,
        guard_problems=_guards(ctx.root, ws.base, engine, engine_before),
    )  # fmt: skip
    save_changeset(ctx.folder, cs)
    state = "ready to apply" if cs.approvable else "not applicable: " + "; ".join(cs.problems())[:300]
    return {"ok": True, "message": f"{len(cs.files)} file(s) changed; {state}", "changeset": True}


def strategy_scope(part_id: str) -> tuple[str, ...]:
    return (f"content/{part_id}/*", "docs/*")


def run_strategy(ctx) -> dict:
    from course_kit.authoring import inspect_course
    from course_kit.content_schema import strategy
    from course_kit.factory.pipeline import strategy_guide

    root, args = ctx.root, ctx.arguments
    part = next(p for p in inspect_course(root).parts if p.part_id == args["part_id"])
    target, current = strategy(args["strategy"]), strategy(part.strategy)
    scope = strategy_scope(part.part_id)
    engine, engine_before = _engine(root)
    context = {
        "part_id": part.part_id,
        "part_title": part.title,
        "from_strategy": f"`{current.id}` ({current.name})",
        "to_strategy": f"`{target.id}` ({target.name})",
        "strategy_id": target.id,
        "chapters": ", ".join(part.chapter_ids),
        "request": args.get("request", "").strip() or "none",
        "strategy_guide": strategy_guide(target.id),
        "diagnostics": _diagnostic_lines(root),
    }
    ws, summary, failure = _agent_in_workspace(
        ctx, "studio_strategy", f"convert {part.part_id} to {target.id}", _gate(), scope, context
    )
    if failure and "the agent failed" in failure:
        remove_workspace(root, ws.path)
        return {"ok": False, "message": failure}
    return _changeset_result(ctx, ws, scope, summary, failure, engine, engine_before)


def run_cue_rewrite(ctx) -> dict:
    from course_kit.authoring import inspect_lesson
    from course_kit.factory.pipeline import LANGUAGE_NAMES
    from course_kit.registry import _read_course

    root, args = ctx.root, ctx.arguments
    lesson = inspect_lesson(root, args["chapter_id"])
    cue = next(c for c in lesson.narration if c.cue == args["cue"])
    language = _read_course(str(root)).language
    context = {
        "chapter_id": lesson.chapter_id,
        "chapter_title": lesson.title,
        "objective": lesson.objective,
        "cue": cue.cue,
        "beat": cue.beat,
        "current_text": cue.text,
        "instruction": args["instruction"],
        "cues": "\n".join(f"- {c.cue} [{c.beat}]: {c.text}" for c in lesson.narration),
        "language_name": LANGUAGE_NAMES.get(language, language),
    }
    ws, summary, failure = _agent_in_workspace(
        ctx, "studio_cue", f"rewrite {lesson.chapter_id} {cue.cue}", lambda _: [], (), context
    )
    try:
        edited = [p for p, h in snapshot(ws.path).items() if ws.base.get(p) != h]
        edited += [p for p in ws.base if not (ws.path / p).exists()]
        answer = ws.path / "build" / "studio" / "answer.json"
        text = None
        if not failure:
            try:
                text = json.loads(answer.read_text(encoding="utf-8")).get("text")
            except (OSError, ValueError, AttributeError):
                text = None
    finally:
        remove_workspace(root, ws.path)
    if failure:
        return {"ok": False, "message": failure}
    if not isinstance(text, str) or not text.strip():
        return {"ok": False, "message": "the agent did not write a text to build/studio/answer.json"}
    notes = [f"the agent also edited {', '.join(sorted(edited))}; those edits were discarded"] if edited else []
    return {
        "ok": True,
        "message": "a new text is ready; review it as a cue proposal",
        "chapter_id": lesson.chapter_id,
        "cue": cue.cue,
        "before": cue.text,
        "text": text,
        "notes": notes,
    }


def run_explain(ctx) -> dict:
    root, args = ctx.root, ctx.arguments
    chapter_id = args.get("chapter_id")
    engine, engine_before = _engine(root)
    holder: dict = {}
    real_gate = _gate()

    def gate(course: Path) -> list[str]:
        ws = holder.get("ws")
        changed = ws is None or any(ws.base.get(p) != h for p, h in snapshot(course).items())
        return real_gate(course) if changed else []

    context = {
        "focus": f" for chapter {chapter_id}" if chapter_id else "",
        "diagnostics": _diagnostic_lines(root, chapter_id),
        "extra": "",
    }
    ws, summary, failure = _agent_in_workspace(
        ctx, "studio_explain", "explain problems", gate, EXPLAIN_SCOPE, context,
        on_workspace=lambda w: holder.__setitem__("ws", w),
    )  # fmt: skip
    if failure and "the agent failed" in failure:
        remove_workspace(root, ws.path)
        return {"ok": False, "message": failure}
    answer = ws.path / "build" / "studio" / "answer.md"
    explanation = answer.read_text(encoding="utf-8") if answer.is_file() else summary
    cs = collect_changes(
        ws, scope=EXPLAIN_SCOPE, checks=(failure,) if failure else (), summary=summary,
        guard_problems=_guards(root, ws.base, engine, engine_before),
    )  # fmt: skip
    result = {"ok": True, "explanation": explanation, "message": "explanation ready"}
    if cs.files:
        save_changeset(ctx.folder, cs)
        result |= {"changeset": True, "message": f"explanation ready; {len(cs.files)} file(s) changed"}
    else:
        remove_workspace(root, ws.path)
    return result


def run_next_chapter(ctx) -> dict:
    from course_kit.factory.pipeline import Factory, Settings, State, StepFailed

    root, args = ctx.root, ctx.arguments
    state = State(root)
    settings = Settings(max_fix_rounds=min(ctx.limits.max_fix_rounds, ctx.limits.max_agent_calls - 1))
    settings.media = _media_setting(root, args)
    stored_narration = state.config.get("narration")
    settings.narration = args.get("narration", True if stored_narration is None else bool(stored_narration))
    agent = AGENT_FACTORY(args)
    if hasattr(agent, "progress"):
        agent.progress = ctx.log
    kwargs = {"media": MEDIA_FACTORY(root)} if MEDIA_FACTORY is not None else {}
    if GATE_FACTORY is not None:
        kwargs["gate"] = GATE_FACTORY()
    factory = Factory(root, agent, settings, log=ctx.log, **kwargs)
    before = set(factory.built_chapters())
    try:
        done = factory.build(limit=1)
    except StepFailed as exc:
        factory.report()
        factory.commit("report")
        return {"ok": False, "message": str(exc)}
    factory.report()
    factory.commit("report")
    built = sorted(set(factory.built_chapters()) - before)
    message = f"built {', '.join(built) or 'nothing new'}" + ("; the whole course is built" if done else "")
    return {"ok": True, "message": message, "built": built}


# --------------------------------------------------------------------------- review


def job_changeset(root, job_id: str) -> ChangeSet | None:
    from course_kit.authoring.project import course_root
    from course_kit.orchestration.jobs import job_dir

    return load_changeset(job_dir(course_root(root), job_id))


def apply_job_changes(root, job_id: str, *, approve: str):
    """Apply a job's reviewed change set (``approve`` = its digest), then remove the worktree."""
    from course_kit.authoring.project import course_root
    from course_kit.orchestration.jobs import job_dir, write_json

    root = course_root(root)
    cs = load_changeset(job_dir(root, job_id))
    if cs is None:
        raise FileNotFoundError(f"job {job_id} has no change set")
    result = apply_changeset(root, cs, approve=approve)
    write_json(job_dir(root, job_id) / "review.json", {"decision": "applied", "verified": result.verified})
    remove_workspace(root, cs.workspace)
    return result


def discard_job_changes(root, job_id: str) -> None:
    """Drop a job's change set: the worktree is removed, the course is not touched."""
    from course_kit.authoring.project import course_root
    from course_kit.orchestration.jobs import job_dir, read_json, write_json

    root = course_root(root)
    folder = job_dir(root, job_id)
    info = folder / "workspace.json"
    if info.is_file():
        remove_workspace(root, Path(read_json(info)["path"]))
    write_json(folder / "review.json", {"decision": "discarded"})


def review_decision(root, job_id: str) -> str:
    from course_kit.authoring.project import course_root
    from course_kit.orchestration.jobs import job_dir

    path = job_dir(course_root(root), job_id) / "review.json"
    return json.loads(path.read_text(encoding="utf-8")).get("decision", "") if path.is_file() else ""
