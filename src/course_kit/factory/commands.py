"""``course-kit new | build | revise | progress``: build a course from the author's material.

    course-kit new MATERIALS [COURSE_DIR] [--title T] [--lang en|fr] [--strategy S|auto]
                   [--exercises auto|always|never]
        scaffold the course, convert the material, then let the agent write the outline, the
        Part 1 specification and the first chapter; narrate, render and review it; open the app.
        ``--strategy`` sets the pedagogical strategy of every part (``auto``: chosen per part);
        ``--exercises`` decides which chapters get coding exercises (default ``auto``).
    course-kit revise "feedback" | --file FEEDBACK.md
        apply the author's feedback to the outline, specifications and built chapters.
    course-kit build [--limit N] [--quality final]
        build every remaining chapter and part (resumable), then write docs/factory_report.md.
    course-kit progress
        show the factory state and the last failure.

The agent is the GitHub Copilot CLI running headless in the course folder (``--agent copilot``,
the default), or any agent program given as a command template (``--agent command --agent-command
"..."``). Every step is
checked (validate, ruff, pytest) and committed, so the history shows what each step changed.
Progress lines carry the wall-clock time; every step reports how long it took, and each command
ends with the time spent per phase (also in ``docs/factory_report.md``).
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
import unicodedata
from importlib import resources
from pathlib import Path

from course_kit.content_schema import STRATEGIES
from course_kit.factory.agent import AGENTS, FACTORY_DIR, CopilotAgent, make_agent
from course_kit.factory.pipeline import (
    EXERCISE_MODES,
    STATE_FILE,
    STRATEGY_AUTO,
    Factory,
    Settings,
    State,
    StepFailed,
    duration,
    run,
    say,
    subprocess_env,
    tail,
)

CONFIG_KEYS = (
    "media",
    "narration",
    "review_frames",
    "max_fix_rounds",
    "model",
    "agent",
    "agent_command",
    "strategy",
    "exercises",
)


# --------------------------------------------------------------------------- scaffolding


def kit_checkout() -> Path | None:
    """The course-kit repository when it is installed from a checkout (editable), else None."""
    import course_kit

    root = Path(course_kit.__file__).resolve().parents[2]
    return root if (root / "copier.yml").exists() and (root / "pyproject.toml").exists() else None


def template_source() -> Path:
    checkout = kit_checkout()
    if checkout:
        return checkout
    return Path(str(resources.files("course_kit").joinpath("_template")))


def slugify(title: str) -> str:
    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_title.lower()).strip("-")
    if not slug or not slug[0].isalpha():
        slug = f"course-{slug}".strip("-")
    return slug[:60].strip("-")


def guess_title(materials: Path, course_dir: Path | None = None) -> str:
    """The brief's title, else the course folder's name, else the materials folder's name."""
    from course_kit.factory.ingest import find_brief

    brief = find_brief(materials)
    if brief:
        for line in brief.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"^#\s+(.+)", line) or re.match(r"^\s*title\s*[:=]\s*(.+)", line, re.I)
            if m:
                return m.group(1).strip()
    if course_dir is not None:
        name = course_dir.name
    else:
        name = materials.stem if materials.is_file() else materials.name
    name = re.sub(r"[_\-]+", " ", name).strip()
    return name[:1].upper() + name[1:] if name else "My Course"


def scaffold(dest: Path, title: str, language: str, log=say, strategy: str = "pwer") -> None:
    from copier import run_copy

    src = template_source()
    slug = slugify(title)
    data = {
        "course_title": title,
        "course_slug": slug,
        "package_name": slug.replace("-", "_"),
        "language": language,
        "part01_title": "Part 1",
        "attribution": "",
        "strategy": strategy if strategy in STRATEGIES else "pwer",
    }
    checkout = kit_checkout()
    if checkout:
        try:
            kit_path = Path(os.path.relpath(checkout, dest)).as_posix()
        except ValueError:  # another drive on Windows
            kit_path = checkout.as_posix()
        data |= {"course_kit_source": "path", "course_kit_path": kit_path}
    else:
        from course_kit import __version__

        # Installed from PyPI: the course depends on at least the installed release.
        release = re.match(r"\d+(\.\d+)*", __version__)
        spec = f">={release.group(0)}" if release and __version__ != "0+unknown" else ""
        if __version__ == "1.0.0" or re.fullmatch(r"\d+\.\d+\.\d+rc\d+", __version__):
            # The first stable wheel and release candidates are distributed on GitHub.
            data |= {"course_kit_source": "git", "course_kit_git_rev": f"v{__version__}"}
        else:
            data |= {"course_kit_source": "pypi", "course_kit_version_spec": spec}
    log(f"scaffolding {dest} from {src}")
    kwargs = {"vcs_ref": "HEAD"} if (src / ".git").exists() else {}
    run_copy(str(src), str(dest), data=data, defaults=True, quiet=True, **kwargs)


def sync_environment(course: Path, narration: bool, log=say) -> None:
    cmd = ["uv", "sync", "--all-groups"] + ([] if narration else ["--no-group", "narration"])
    log("installing the course environment (the first time can take several minutes) ...")
    code, out = run(cmd, course, 3600)
    if code != 0:
        raise StepFailed(f"'{' '.join(cmd)}' failed:\n{tail(out, 2000)}")


# --------------------------------------------------------------------------- app


def open_app(course: Path, log=say) -> str | None:
    """Start the course app in the background and return its local URL (the browser opens itself)."""
    log_path = course / FACTORY_DIR / "streamlit.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    flags = 0
    if sys.platform == "win32":
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
    env = subprocess_env()
    with log_path.open("w", encoding="utf-8") as out:
        subprocess.Popen(
            ["uv", "run", "streamlit", "run", "streamlit_app.py"],
            cwd=course,
            stdout=out,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            creationflags=flags,
            env=env,
        )
    for _ in range(60):
        time.sleep(1)
        m = re.search(r"Local URL:\s*(\S+)", log_path.read_text(encoding="utf-8", errors="replace"))
        if m:
            log(f"app running at {m.group(1)} (log: {log_path})")
            return m.group(1)
    log(f"the app did not report a URL yet; see {log_path}")
    return None


# --------------------------------------------------------------------------- commands


def _settings(args, state: State) -> Settings:
    stored = state.config
    values = {k: getattr(args, k, None) for k in CONFIG_KEYS}
    values = {k: (v if v is not None else stored.get(k)) for k, v in values.items()}
    settings = Settings()
    for key in ("media", "narration", "review_frames", "max_fix_rounds", "strategy", "exercises"):
        if values[key] is not None:
            setattr(settings, key, values[key])
    if getattr(args, "parts_hint", None):
        settings.parts_hint = args.parts_hint
    state.config.update({k: v for k, v in values.items() if v is not None})
    state.save()
    return settings


def _factory(args, course: Path) -> Factory:
    state = State(course)
    settings = _settings(args, state)
    config = state.config
    agent = make_agent(
        getattr(args, "agent", None) or config.get("agent"),
        model=args.model or config.get("model"),
        command=getattr(args, "agent_command", None) or config.get("agent_command"),
        timeout_s=args.agent_timeout * 60,
    )
    problem = agent.available()
    if problem:
        raise StepFailed(problem)
    factory = Factory(course, agent, settings)
    if settings.media:
        missing = factory.media.missing_tools()
        if missing:
            raise StepFailed(
                f"{', '.join(missing)} not found on PATH: install MiKTeX or TeX Live to render videos "
                "(or run with --no-media for content and activities only)"
            )
    return factory


def _course_root(args) -> Path:
    root = Path(args.course).resolve() if getattr(args, "course", None) else Path.cwd().resolve()
    for directory in (root, *root.parents):
        if (directory / "content" / "course.json").exists():
            return directory
    raise StepFailed(f"no course at or above {root} (content/course.json not found); use --course DIR")


def _finish(factory: Factory, ok: bool, open_it: bool, what: str, started: float) -> int:
    report = factory.report()
    factory.commit("report")
    say(f"\nreport: {report}")
    say(factory.timing_summary(run_seconds=time.monotonic() - started))
    if ok and open_it:
        open_app(factory.course)
    if ok:
        say(what)
    return 0 if ok else 1


def _stopped_timing(course: Path, started: float) -> None:
    """After a failure: how long this run took and the time recorded so far."""
    if (course / STATE_FILE).exists():
        factory = Factory(course, CopilotAgent(), log=lambda _: None)
        say(factory.timing_summary(run_seconds=time.monotonic() - started))


def cmd_new(args) -> int:
    started = time.monotonic()
    materials = Path(args.materials).resolve()
    if not materials.exists():
        say(f"materials not found: {materials}")
        return 2
    given_dir = Path(args.course_dir).resolve() if args.course_dir else None
    title = args.title or guess_title(materials, given_dir)
    course = given_dir or Path.cwd() / slugify(title)
    strategy = args.strategy or State(course).config.get("strategy") or "pwer"
    scaffold_s = 0.0
    try:
        if (course / "content" / "course.json").exists():
            say(f"resuming the course in {course}")
        else:
            if course.exists() and any(course.iterdir()):
                say(f"{course} exists and is not empty; choose another COURSE_DIR")
                return 2
            t0 = time.monotonic()
            scaffold(course, title, args.lang, strategy=strategy)
            run(["git", "init", "-q", "-b", "main"], course)
            scaffold_s = time.monotonic() - t0
            say(f"  scaffolded in {duration(scaffold_s)} (strategy: {strategy})")
        from course_kit.factory.ingest import ingest

        say(f"converting the material in {materials} ...")
        t0 = time.monotonic()
        records = ingest(materials, course)
        ingest_s = time.monotonic() - t0
        say(f"  {len(records)} files in sources/ (see sources/digest.md) in {duration(ingest_s)}")
        factory = _factory(args, course)
        if scaffold_s:
            factory.state.record("scaffold", "done", wall_seconds=scaffold_s)
        factory.state.record("material", "done", wall_seconds=ingest_s)
        factory.commit("scaffold and source material")
        if not factory.state.done("environment"):
            t0 = time.monotonic()
            sync_environment(course, factory.settings.narration)
            took = time.monotonic() - t0
            factory.state.record("environment", "done", wall_seconds=took)
            say(f"  environment installed in {duration(took)}")
        part, chapter = factory.preview()
    except StepFailed as exc:
        say(f"\nstopped: {exc}\nFix the cause and run the same command again: finished steps are skipped.")
        if (course / "content" / "course.json").exists():
            Factory(course, CopilotAgent()).report()
            _stopped_timing(course, started)
        return 1
    return _finish(
        factory,
        True,
        not args.no_open,
        f"\nPreview ready in {course} after {duration(time.monotonic() - started)}:\n"
        f"  outline: docs/course_outline.md · first chapter: {chapter['id']} {chapter['title']}\n"
        "  review it in the app, then either\n"
        '    course-kit revise "what to change"     (iterate on the preview)\n'
        "    course-kit build                       (build the whole course)",
        started,
    )


def cmd_build(args) -> int:
    started = time.monotonic()
    try:
        course = _course_root(args)
        factory = _factory(args, course)
        done = factory.build(limit=args.limit, quality=args.quality)
    except StepFailed as exc:
        say(f"\nstopped: {exc}\nFix the cause and run 'course-kit build' again: finished steps are skipped.")
        try:
            course = _course_root(args)
            Factory(course, CopilotAgent()).report()
            _stopped_timing(course, started)
        except StepFailed:
            pass
        return 1
    took = duration(time.monotonic() - started)
    message = (
        f"\nThe whole course is built (this run: {took})."
        if done
        else f"\nPartial build finished in {took}; run 'course-kit build' to continue."
    )
    return _finish(factory, True, args.open, message, started)


def cmd_revise(args) -> int:
    started = time.monotonic()
    feedback = Path(args.file).read_text(encoding="utf-8") if args.file else (args.feedback or "")
    if not feedback.strip():
        say('give the feedback as text (course-kit revise "...") or with --file FEEDBACK.md')
        return 2
    try:
        course = _course_root(args)
        factory = _factory(args, course)
        redo = factory.revise(feedback)
    except StepFailed as exc:
        say(f"\nstopped: {exc}")
        return 1
    message = (
        f"\nRevision applied in {duration(time.monotonic() - started)}; re-rendered: {', '.join(redo) or 'nothing'}."
    )
    return _finish(factory, True, not args.no_open, message, started)


def cmd_progress(args) -> int:
    try:
        course = _course_root(args)
    except StepFailed as exc:
        say(exc)
        return 2
    state = State(course)
    if not state.steps:
        say("no factory steps recorded in this course")
        return 0
    for sid, e in state.steps.items():
        wall = e.get("wall_seconds", e.get("seconds", 0))
        say(f"{e['status']:<8} {sid:<32} {wall / 60:6.1f} min  {e.get('premium_requests', 0):g} PR")
    factory = Factory(course, CopilotAgent(), log=lambda _: None)
    report = factory.report()
    say(factory.timing_summary())
    say(f"report: {report}")
    return 0


# --------------------------------------------------------------------------- parsers


def _common(p) -> None:
    p.add_argument("--agent", choices=AGENTS, default=None, help="agent backend (default: copilot)")
    p.add_argument(
        "--agent-command",
        help="with --agent command: the agent program and its arguments, with {prompt}, {task}, {course}, {model}",
    )
    p.add_argument("--model", help="agent model (Copilot: default is the CLI's or your organization's choice)")
    p.add_argument("--agent-timeout", type=float, default=90, help="minutes per agent call (default 90)")
    p.add_argument("--media", action=argparse.BooleanOptionalAction, default=None, help="narrate and render videos")
    p.add_argument(
        "--narration", action=argparse.BooleanOptionalAction, default=None, help="Kokoro voice (else silent videos)"
    )
    p.add_argument(
        "--review-frames", action=argparse.BooleanOptionalAction, default=None, help="agent review of video frames"
    )
    p.add_argument("--max-fix-rounds", type=int, default=None, help="agent fix attempts per failing check (default 2)")
    p.add_argument(
        "--exercises",
        choices=EXERCISE_MODES,
        default=None,
        help="coding exercises: in chapters that teach a method (auto, the default), in every chapter, or never",
    )


def add_parsers(sub) -> None:
    p = sub.add_parser("new", help="create a course from source material and build a first chapter to review")
    p.add_argument("materials", help="folder (or file) with the material: slides, LaTeX, documents, notebooks, code")
    p.add_argument("course_dir", nargs="?", help="new course folder (default: ./<course-slug>)")
    p.add_argument("--title", help="course title (default: the brief's title or the folder name)")
    p.add_argument("--lang", choices=["en", "fr"], default="en", help="course language (default en)")
    p.add_argument("--parts-hint", help="guidance for the outline, e.g. 'two parts, about eight chapters each'")
    p.add_argument(
        "--strategy",
        choices=[*STRATEGIES, STRATEGY_AUTO],
        default=None,
        help="pedagogical strategy of every part (default pwer); 'auto' lets the outline choose per part",
    )
    p.add_argument("--no-open", action="store_true", help="do not start the app at the end")
    _common(p)
    p.set_defaults(func=cmd_new)

    p = sub.add_parser("revise", help="apply the author's feedback to the outline and the chapters built so far")
    p.add_argument("feedback", nargs="?", help="what to change (or use --file)")
    p.add_argument("--file", help="Markdown/text file with the feedback")
    p.add_argument("--course", help="course folder (default: the current one)")
    p.add_argument("--no-open", action="store_true", help="do not start the app at the end")
    _common(p)
    p.set_defaults(func=cmd_revise)

    p = sub.add_parser("build", help="build every remaining chapter and part of the outline (resumable)")
    p.add_argument("--course", help="course folder (default: the current one)")
    p.add_argument("--limit", type=int, help="build at most N more chapters, then stop")
    p.add_argument("--quality", choices=["draft", "final"], default="draft", help="final also renders 1080p videos")
    p.add_argument("--open", action="store_true", help="start the app at the end")
    _common(p)
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("progress", help="show the factory steps of this course and write docs/factory_report.md")
    p.add_argument("--course", help="course folder (default: the current one)")
    p.set_defaults(func=cmd_progress)
