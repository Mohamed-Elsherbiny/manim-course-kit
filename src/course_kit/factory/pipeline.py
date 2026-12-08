"""The resumable course factory: agent steps, automatic checks, media, commits and reports.

Every unit of work is a *step* with a stable id (``outline``, ``spec:part01``,
``chapter:part01:S01``, ``media:part01:S01``, ``review:part01:S01``, ``wrapup:part01`` ...)
recorded in ``build/factory/state.json``. A finished step is skipped when a command runs again,
so an interrupted ``course-kit new`` or ``course-kit build`` simply resumes. After every agent step
the factory runs deterministic checks (validate, ruff, pytest); failures go back to the agent a
bounded number of times. Each passed step is committed to Git, so every change can be reviewed
or reverted.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from importlib import resources
from pathlib import Path
from string import Template

from course_kit.content_schema import resolve_source
from course_kit.factory.agent import FACTORY_DIR, Agent, AgentResult

STATE_FILE = FACTORY_DIR / "state.json"
OUTLINE_FILE = Path("docs") / "course_outline.json"
REPORT_FILE = Path("docs") / "factory_report.md"
STRATEGY_AUTO = "auto"
# Coding exercises in chapters: where the chapter teaches a method (auto), in every chapter, or never.
EXERCISE_MODES = ("auto", "always", "never")


def say(message: str) -> None:
    """Print a progress line with the wall-clock time, e.g. ``[14:02:31] [step] outline ...``."""
    stamp = datetime.now().strftime("%H:%M:%S")
    lines = str(message).split("\n")
    # Blank lines and continuation lines stay unstamped so multi-line messages read as one block.
    lead = next((i for i, line in enumerate(lines) if line.strip()), None)
    if lead is not None:
        lines[lead] = f"[{stamp}] {lines[lead]}"
    print("\n".join(lines), flush=True)


def duration(seconds: float) -> str:
    """``42 s``, ``3.5 min`` or ``1 h 05 min``."""
    if seconds < 60:
        return f"{seconds:.0f} s"
    if seconds < 3600:
        return f"{seconds / 60:.1f} min"
    hours, rest = divmod(int(round(seconds)), 3600)
    return f"{hours} h {rest // 60:02d} min"


def phase(step_id: str) -> str:
    """The phase of a step id: ``chapter:part01:S01`` -> ``chapter``."""
    return step_id.split(":", 1)[0]


def strategy_guide(strategy_id: str) -> str:
    """The prompt guide of a pedagogical strategy (``factory/prompts/strategies/<id>.md``)."""
    from course_kit.content_schema import strategy

    name = strategy(strategy_id).id
    return (
        resources.files("course_kit.factory")
        .joinpath("prompts", "strategies", f"{name}.md")
        .read_text(encoding="utf-8")
    )


LANGUAGE_NAMES = {"en": "English", "fr": "French"}
TAIL = 6000


class StepFailed(RuntimeError):
    """A step could not be completed; the state records it and the command can be re-run."""


def tail(text: str, n: int = TAIL) -> str:
    return text if len(text) <= n else "..." + text[-n:]


def subprocess_env() -> dict[str, str]:
    """Environment for uv and the course tools started by the factory."""
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "NO_COLOR": "1"}
    env.pop("VIRTUAL_ENV", None)  # let uv pick the course environment, not the factory's
    # Corporate proxies re-sign TLS traffic: trust the operating system's certificate store.
    env.setdefault("UV_NATIVE_TLS", "1")
    return env


def run(cmd: list[str], cwd: Path, timeout: float | None = None) -> tuple[int, str]:
    """Run a command, returning (exit code, combined output); a missing program or timeout is a failure."""
    env = subprocess_env()
    try:
        proc = subprocess.run(
            cmd,
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
        )
    except FileNotFoundError as exc:
        return 127, str(exc)
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {timeout} s: {' '.join(cmd)}"
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def default_gate(course: Path) -> list[str]:
    """Deterministic checks after an agent step; returns problem reports (empty when all pass)."""
    run(["uv", "run", "ruff", "check", "--fix", "-q", "."], course, 600)
    run(["uv", "run", "ruff", "format", "-q", "."], course, 600)
    problems = []
    checks = [
        ("course-kit validate", ["uv", "run", "course-kit", "validate"], 600),
        ("ruff check", ["uv", "run", "ruff", "check", "."], 600),
        ("pytest", ["uv", "run", "pytest", "-q", "-x", "--no-header", "-p", "no:cacheprovider"], 2400),
    ]
    for name, cmd, timeout in checks:
        code, out = run(cmd, course, timeout)
        if code != 0:
            problems.append(f"$ {name} (exit {code})\n{tail(out, 4000)}")
    return problems


# --------------------------------------------------------------------------- state


class State:
    def __init__(self, course: Path):
        self.path = course / STATE_FILE
        self.data = {"version": 1, "steps": {}, "config": {}, "revisions": 0}
        if self.path.exists():
            self.data.update(json.loads(self.path.read_text(encoding="utf-8")))

    @property
    def steps(self) -> dict:
        return self.data["steps"]

    @property
    def config(self) -> dict:
        return self.data["config"]

    def done(self, step_id: str) -> bool:
        return self.steps.get(step_id, {}).get("status") == "done"

    def record(self, step_id: str, status: str, **info) -> None:
        entry = self.steps.setdefault(step_id, {"attempts": 0, "seconds": 0.0, "premium_requests": 0.0})
        entry["status"] = status
        entry["updated"] = datetime.now().isoformat(timespec="seconds")
        for key in ("seconds", "premium_requests", "wall_seconds"):
            if key in info or key in entry:
                entry[key] = round(entry.get(key, 0.0) + info.pop(key, 0.0), 2)
        entry.update(info)
        self.save()

    def reset(self, step_id: str) -> None:
        if step_id in self.steps:
            self.steps[step_id]["status"] = "pending"
            self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")


# --------------------------------------------------------------------------- media


class Media:
    """Narration, draft/final renders and frame extraction through the course's own environment."""

    def __init__(self, course: Path, narration: bool = True, runner: Callable = run):
        self.course, self.narration, self.run = course, narration, runner

    def missing_tools(self) -> list[str]:
        return [t for t in ("latex", "dvisvgm") if not shutil.which(t)]

    def setup_narration(self) -> tuple[bool, str]:
        return self._ok(["uv", "run", "--group", "narration", "course-kit", "narrate", "setup"], 3600)

    def narrate(self, part: str, chapter: str) -> tuple[bool, str]:
        cmd = ["uv", "run", "--group", "narration", "course-kit", "narrate", "generate"]
        return self._ok([*cmd, "--part", part, "--chapter", chapter], 3600)

    def render(self, part: str, chapter: str, quality: str = "draft") -> tuple[bool, str]:
        cmd = ["uv", "run", "course-kit", "render", "--part", part, "--chapter", chapter, "--quality", quality]
        return self._ok(cmd, 3600)

    def frames(self, part: str, chapter: str) -> list[str]:
        """One frame at the end of every cue (the static hold of each beat)."""
        timing = self.course / "assets" / "captions" / part / f"{chapter}_timing.json"
        video = self.course / "assets" / "video" / part / f"{chapter}.mp4"
        if not (timing.exists() and video.exists()):
            return []
        cues = json.loads(timing.read_text(encoding="utf-8"))["cues"]
        times = [f"{max(float(c['start']), float(c['end']) - 0.3):.2f}" for c in cues]
        code, out = self.run(["uv", "run", "course-kit", "frames", str(video), *times], self.course, 900)
        if code != 0:
            return []
        paths = [Path(line.strip()) for line in out.splitlines() if line.strip().lower().endswith(".png")]
        return [p.relative_to(self.course).as_posix() if p.is_absolute() else p.as_posix() for p in paths]

    def _ok(self, cmd: list[str], timeout: float) -> tuple[bool, str]:
        code, out = self.run(cmd, self.course, timeout)
        return code == 0, out


# --------------------------------------------------------------------------- factory


@dataclass
class Settings:
    media: bool = True
    narration: bool = True
    review_frames: bool = True
    max_fix_rounds: int = 2
    commit: bool = True
    parts_hint: str = "Use as many parts as the material needs (usually one to four)."
    chapters_hint: str = "six to ten"
    strategy: str = "pwer"  # pedagogical strategy of every part, or "auto" (the outline chooses per part)
    exercises: str = "auto"  # coding exercises: "auto" (chapters that teach a method), "always" or "never"


def exercise_guide(mode: str) -> str:
    """What the chapter agent is told about coding exercises (``factory/prompts/exercises.md``)."""
    if mode == "never":
        return "Do not add coding `exercises` to this chapter."
    when = (
        "Add one to three coding `exercises` to this chapter."
        if mode == "always"
        else "Add coding `exercises` when this chapter teaches a method, algorithm or computation that learners "
        "should implement themselves in Python (an estimator, a filter, a simulation, a fit); leave them out of "
        "purely conceptual chapters."
    )
    guide = resources.files("course_kit.factory").joinpath("prompts", "exercises.md").read_text(encoding="utf-8")
    return f"{guide}\n{when}\n"


def _template(name: str) -> Template:
    text = resources.files("course_kit.factory").joinpath("prompts", f"{name}.md").read_text(encoding="utf-8")
    return Template(text)


class Factory:
    def __init__(
        self,
        course: Path,
        agent: Agent,
        settings: Settings | None = None,
        gate: Callable[[Path], list[str]] = default_gate,
        media: Media | None = None,
        log: Callable[[str], None] = say,
    ):
        self.course = course.resolve()
        self.agent, self.settings, self.gate, self.log = agent, settings or Settings(), gate, log
        self.media = media or Media(self.course, narration=self.settings.narration)
        self.state = State(self.course)
        self.started = time.monotonic()

    def elapsed(self) -> str:
        """Time since this factory run started (one command)."""
        return duration(time.monotonic() - self.started)

    def timed(self, what: str, action: Callable[[], tuple[bool, str]]) -> tuple[bool, str, float]:
        """Run a media action and log how long it took."""
        t0 = time.monotonic()
        ok, out = action()
        seconds = time.monotonic() - t0
        self.log(f"  {what}: {'done' if ok else 'FAILED'} in {duration(seconds)}")
        return ok, out, seconds

    # ---------------------------------------------------------------- context

    def course_json(self) -> dict:
        return json.loads((self.course / "content" / "course.json").read_text(encoding="utf-8"))

    def outline(self) -> dict:
        path = self.course / OUTLINE_FILE
        if not path.exists():
            raise StepFailed(f"{OUTLINE_FILE.as_posix()} is missing; run the outline step first")
        return json.loads(path.read_text(encoding="utf-8"))

    def package(self) -> str:
        answers = self.course / ".copier-answers.yml"
        if answers.exists():
            m = re.search(r"^package_name:\s*['\"]?([A-Za-z_][\w]*)", answers.read_text(encoding="utf-8"), re.M)
            if m:
                return m.group(1)
        found = [p.name for p in (self.course / "src").iterdir() if (p / "__init__.py").exists()]
        return found[0] if found else "course"

    def brief(self) -> str:
        index = self.course / "sources" / "index.json"
        if index.exists():
            brief = json.loads(index.read_text(encoding="utf-8")).get("brief")
            if brief:
                return f"`{brief}`"
        return "none provided"

    def common(self, step_title: str) -> dict:
        course = self.course_json()
        lang = course.get("language", "en")
        return {
            "step_title": step_title,
            "course_title": course.get("title", ""),
            "package": self.package(),
            "language": lang,
            "language_name": LANGUAGE_NAMES.get(lang, lang),
            "brief": self.brief(),
        }

    def built_chapters(self) -> list[str]:
        return [
            s.split(":")[2] for s, e in self.state.steps.items() if s.startswith("chapter:") and e["status"] == "done"
        ]

    def recorded_sources(self) -> str:
        """Built chapters' ``sources`` from lesson.json, one line each; unsafe paths are left out."""
        built, lines = set(self.built_chapters()), []
        for pid in self.course_json().get("parts", {}):
            try:
                lesson = json.loads((self.course / "content" / pid / "lesson.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            for ch in lesson.get("chapters", []):
                refs = ch.get("sources")
                if ch.get("id") not in built or not isinstance(refs, list):
                    continue
                safe = []
                for ref in refs:
                    try:
                        resolve_source(self.course, ref)
                    except ValueError:
                        continue
                    safe.append(f"`{ref}`")
                if safe:
                    lines.append(f"- {ch['id']}: {', '.join(safe)}")
        return "\n".join(lines) or "none recorded"

    # ---------------------------------------------------------------- git

    def git(self, *args: str) -> tuple[int, str]:
        return run(["git", *args], self.course, 300)

    def commit(self, message: str) -> None:
        if not self.settings.commit:
            return
        self.git("add", "-A")
        if self.git("diff", "--cached", "--quiet")[0] == 0:
            return
        identity = (
            []
            if self.git("config", "user.email")[1].strip()
            else ["-c", "user.name=course-kit factory", "-c", "user.email=course-kit@localhost"]
        )
        code, out = self.git(*identity, "commit", "-q", "-m", f"factory: {message}")
        if code != 0:
            self.log(f"  warning: git commit failed: {tail(out, 300)}")

    def head(self) -> str:
        return self.git("rev-parse", "HEAD")[1].strip()

    def changed_since(self, rev: str) -> set[str]:
        code, out = self.git("diff", "--name-only", rev, "HEAD")
        return set(out.split()) if code == 0 else set()

    # ---------------------------------------------------------------- agent steps

    def write_prompt(self, step_id: str, title: str, template: str, **ctx) -> Path:
        values = {**self.common(title), **ctx}
        task = _template(template).safe_substitute(values)
        text = _template("common").safe_substitute({**values, "task": task})
        path = self.course / FACTORY_DIR / "prompts" / f"{step_id.replace(':', '_')}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def _call(self, step_id: str, prompt: Path) -> AgentResult:
        self.log(f"  agent {self.agent.name}: {step_id} (usually 2-10 min; progress every 30 s) ...")
        result = self.agent.run(step_id, prompt, self.course)
        self.state.record(step_id, "running", seconds=result.seconds, premium_requests=result.premium_requests)
        self.log(f"  agent finished in {duration(result.seconds)} ({'ok' if result.ok else 'FAILED'})")
        if not result.ok:
            self.state.record(step_id, "failed", error=tail(result.summary, 2000))
            raise StepFailed(f"{step_id}: the agent failed:\n{tail(result.summary, 2000)}")
        return result

    def checked(self, step_id: str) -> None:
        """Run the gate; send failures back to the agent up to ``max_fix_rounds`` times."""
        for round_ in range(self.settings.max_fix_rounds + 1):
            self.log("  checks: validate, ruff, pytest ...")
            t0 = time.monotonic()
            problems = self.gate(self.course)
            took = duration(time.monotonic() - t0)
            if not problems:
                self.log(f"  checks passed in {took}")
                return
            self.log(f"  checks failed in {took} ({len(problems)} problem group(s))")
            if round_ == self.settings.max_fix_rounds:
                break
            prompt = self.write_prompt(
                f"{step_id}:fix{round_ + 1}",
                f"fix checks after {step_id}",
                "fix",
                failed_step=step_id,
                problems=tail("\n\n".join(problems)),
            )
            self._call(f"{step_id}", prompt)
        self.state.record(step_id, "failed", error=tail("\n\n".join(problems), 3000))
        raise StepFailed(f"{step_id}: checks still failing after {self.settings.max_fix_rounds} fix rounds")

    def agent_step(self, step_id: str, title: str, template: str, **ctx) -> bool:
        """Run one agent step unless it is already done; returns True when it ran."""
        if self.state.done(step_id):
            self.log(f"[skip] {step_id} (done)")
            return False
        self.log(f"[step] {step_id}: {title}")
        t0 = time.monotonic()
        entry = self.state.steps.get(step_id, {})
        agent_before = entry.get("seconds", 0.0)
        self.state.record(step_id, "running", attempts=entry.get("attempts", 0) + 1)
        try:
            result = self._call(step_id, self.write_prompt(step_id, title, template, **ctx))
            self.checked(step_id)
            self.commit(f"{step_id} ({title})")
        except StepFailed:
            self.state.record(step_id, self.state.steps[step_id]["status"], wall_seconds=time.monotonic() - t0)
            raise
        wall = time.monotonic() - t0
        agent = self.state.steps[step_id].get("seconds", 0.0) - agent_before
        self.state.record(step_id, "done", summary=tail(result.summary, 1500), wall_seconds=wall)
        self.log(
            f"[done] {step_id} in {duration(wall)} (agent {duration(agent)}, checks and commit "
            f"{duration(max(0.0, wall - agent))}) · elapsed {self.elapsed()}"
        )
        return True

    # ---------------------------------------------------------------- course steps

    def part_strategy(self, part: dict) -> str:
        """The part's pedagogical strategy: the outline's choice, else the course setting (default pwer)."""
        from course_kit.content_schema import DEFAULT_STRATEGY, STRATEGIES

        chosen = part.get("strategy")
        if chosen in STRATEGIES:
            return chosen
        return self.settings.strategy if self.settings.strategy in STRATEGIES else DEFAULT_STRATEGY

    def strategy_instructions(self) -> str:
        from course_kit.content_schema import STRATEGY_SPECS

        if self.settings.strategy == STRATEGY_AUTO:
            options = "\n".join(f"   - `{s.id}`: {s.name}" for s in STRATEGY_SPECS.values())
            return (
                "Choose a pedagogical strategy for each part, the one that best fits its material and goals, "
                "and record it as `strategy` with a one-sentence `strategy_reason`:\n" + options
            )
        spec = STRATEGY_SPECS.get(self.settings.strategy, STRATEGY_SPECS["pwer"])
        return f'Every part uses the pedagogical strategy `{spec.id}` ({spec.name}): set `"strategy": "{spec.id}"`.'

    def outline_step(self) -> None:
        self.agent_step(
            "outline",
            "course brief and outline",
            "outline",
            parts_hint=self.settings.parts_hint,
            chapters_hint=self.settings.chapters_hint,
            strategy_instructions=self.strategy_instructions(),
        )

    def spec_step(self, part: dict) -> None:
        self.agent_step(
            f"spec:{part['id']}",
            f"specification of {part['id']}",
            "spec",
            part_id=part["id"],
            part_title=part["title"],
            strategy_guide=strategy_guide(self.part_strategy(part)),
        )

    def chapter_step(self, part: dict, chapter: dict) -> None:
        pid, cid = part["id"], chapter["id"]
        built = self.built_chapters()
        if pid == "part01" and not built:
            note = (
                "This is the first chapter of the course. The repository still contains the template's example "
                "(chapter S01 'A First Look at a Step Response', scene `FirstLook`, activity A01 and its coding "
                f"exercise, `src/{self.package()}/core/example.py`, `src/{self.package()}/course/part01.py`, "
                "`scripts/generate_part01_data.py`, their tests and data). Replace the example with this chapter: "
                "reuse files where they fit, delete example code, content, tests and generated data that do not "
                "belong to the real course, set the part's `title`, `short_title` and `teaching_sequence` from the "
                "outline, set `narration_preview` in `content/course.json` to the first cues of this chapter and "
                "replace the subject rules stub in `.github/instructions/` with the course's real conventions "
                "(notation, units, color meanings, numerical conventions)."
            )
        elif not any(c in built for c in (ch["id"] for ch in part["chapters"])):
            note = (
                f"This is the first chapter of {pid}: create `content/{pid}/lesson.json`, "
                f"`content/{pid}/narration/`, `animations/{pid}.py` and `src/{self.package()}/course/{pid}.py` "
                f"following the structure of part01, and register `{pid}` in `parts` of `content/course.json` "
                "(label from the outline)."
            )
        else:
            note = ""
        self.agent_step(
            f"chapter:{pid}:{cid}",
            f"chapter {cid} {chapter['title']}",
            "chapter",
            part_id=pid,
            chapter_id=cid,
            chapter_title=chapter["title"],
            chapter_json=json.dumps(chapter, indent=2, ensure_ascii=False),
            sources=", ".join(f"`{s}`" for s in chapter.get("sources", [])) or "see the outline",
            first_chapter_note=note,
            built=", ".join(built) or "none",
            strategy_guide=strategy_guide(self.part_strategy(part)),
            exercise_guide=exercise_guide(self.settings.exercises),
        )

    def _scene_class(self, pid: str, cid: str) -> str:
        path = self.course / "content" / pid / "lesson.json"
        try:
            lesson = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return f"the scene of {cid}"
        return next((c["scene_class"] for c in lesson.get("chapters", []) if c.get("id") == cid), cid)

    def render_with_fixes(self, pid: str, cid: str, quality: str = "draft") -> None:
        for round_ in range(self.settings.max_fix_rounds + 1):
            self.log(f"  render {pid}/{cid} ({quality}) ...")
            ok, out, _ = self.timed(f"render {pid}/{cid} ({quality})", lambda: self.media.render(pid, cid, quality))
            if ok:
                return
            if round_ == self.settings.max_fix_rounds:
                break
            step = f"media:{pid}:{cid}:renderfix{round_ + 1}"
            prompt = self.write_prompt(
                step,
                f"fix the render of {cid}",
                "render_fix",
                part_id=pid,
                chapter_id=cid,
                scene_class=self._scene_class(pid, cid),
                error=tail(out, 5000),
            )
            self._call(f"media:{pid}:{cid}", prompt)
            self.checked(f"media:{pid}:{cid}")
        self.state.record(f"media:{pid}:{cid}", "failed", error=tail(out, 3000))
        raise StepFailed(f"render of {pid}/{cid} still fails:\n{tail(out, 1500)}")

    def media_step(self, pid: str, cid: str) -> None:
        """Narration + draft render (with render fixes), then a visual review of the frames."""
        if not self.settings.media:
            return
        step = f"media:{pid}:{cid}"
        if not self.state.done(step):
            self.log(f"[step] {step}: narration and draft video")
            self.state.record(step, "running")
            t0 = time.time()
            if self.settings.narration:
                if not self.state.done("narration-setup"):
                    self.log("  narration setup (downloads the Kokoro model once) ...")
                    ok, out, took = self.timed("narration setup", self.media.setup_narration)
                    if not ok:
                        self.state.record(step, "failed", error=tail(out, 3000))
                        raise StepFailed(f"narration setup failed:\n{tail(out, 1500)}")
                    self.state.record("narration-setup", "done", seconds=took, wall_seconds=took)
                self.log(f"  narrate {pid}/{cid} ...")
                ok, out, _ = self.timed(f"narration of {pid}/{cid}", lambda: self.media.narrate(pid, cid))
                if not ok:
                    self.state.record(step, "failed", error=tail(out, 3000))
                    raise StepFailed(f"narration of {pid}/{cid} failed:\n{tail(out, 1500)}")
            self.render_with_fixes(pid, cid)
            self.commit(f"{step} (narration and draft video)")
            took = time.time() - t0
            self.state.record(step, "done", seconds=took, wall_seconds=took)
            self.log(f"[done] {step} in {duration(took)} · elapsed {self.elapsed()}")
        review = f"review:{pid}:{cid}"
        if self.settings.review_frames and not self.state.done(review):
            frames = self.media.frames(pid, cid)
            if not frames:
                self.log(f"  no frames for {cid}; visual review skipped")
                return
            before = self.head()
            self.agent_step(
                review,
                f"visual review of {cid}",
                "frames",
                part_id=pid,
                chapter_id=cid,
                frames="\n".join(f"{i}. `{f}`" for i, f in enumerate(frames, start=1)),
            )
            changed = self.changed_since(before)
            if any(f.startswith(("animations/", f"content/{pid}/narration/")) for f in changed):
                self.log(f"  the review changed the scene: re-rendering {cid}")
                if self.settings.narration:
                    self.timed(f"narration of {pid}/{cid}", lambda: self.media.narrate(pid, cid))
                self.render_with_fixes(pid, cid)
                self.commit(f"{step} (re-render after review)")

    def wrapup_step(self, part: dict) -> None:
        self.agent_step(
            f"wrapup:{part['id']}",
            f"finish {part['id']}",
            "wrapup",
            part_id=part["id"],
            part_title=part["title"],
            strategy_guide=strategy_guide(self.part_strategy(part)),
        )

    def final_render(self, part: dict) -> None:
        step = f"final:{part['id']}"
        if self.state.done(step) or not self.settings.media:
            return
        self.log(f"[step] {step}: final-quality videos")
        t0 = time.monotonic()
        for ch in part["chapters"]:
            self.render_with_fixes(part["id"], ch["id"], "final")
        self.commit(f"{step} (final videos)")
        took = time.monotonic() - t0
        self.state.record(step, "done", seconds=took, wall_seconds=took)
        self.log(f"[done] {step} in {duration(took)} · elapsed {self.elapsed()}")

    # ---------------------------------------------------------------- workflows

    def chapters(self) -> list[tuple[dict, dict]]:
        return [(part, ch) for part in self.outline()["parts"] for ch in part["chapters"]]

    def preview(self) -> tuple[dict, dict]:
        """``course-kit new``: outline, Part 1 specification and the first chapter with its video."""
        self.outline_step()
        part, chapter = self.chapters()[0]
        self.spec_step(part)
        self.chapter_step(part, chapter)
        self.media_step(part["id"], chapter["id"])
        self.state.config["preview_done"] = True
        self.state.save()
        return part, chapter

    def build(self, limit: int | None = None, quality: str = "draft") -> bool:
        """``course-kit build``: every remaining chapter and part; True when the whole course is built."""
        self.outline_step()
        built = 0
        for part in self.outline()["parts"]:
            self.spec_step(part)
            for ch in part["chapters"]:
                if not self.state.done(f"chapter:{part['id']}:{ch['id']}"):
                    if limit is not None and built >= limit:
                        self.log(f"chapter limit ({limit}) reached; run 'course-kit build' again to continue")
                        return False
                    built += 1
                self.chapter_step(part, ch)
                self.media_step(part["id"], ch["id"])
            self.wrapup_step(part)
        if quality == "final":
            for part in self.outline()["parts"]:
                self.final_render(part)
        return True

    def revise(self, feedback: str) -> list[str]:
        """Apply author feedback; re-run media for built chapters whose narration or scenes changed."""
        n = self.state.data.get("revisions", 0) + 1
        before = self.head()
        self.agent_step(
            f"revise:{n}",
            f"revision {n}",
            "revise",
            feedback=feedback,
            built=", ".join(self.built_chapters()) or "none",
            chapter_sources=self.recorded_sources(),
        )
        self.state.data["revisions"] = n
        self.state.save()
        changed = self.changed_since(before)
        redo = []
        for part, ch in self.chapters():
            pid, cid = part["id"], ch["id"]
            if not self.state.done(f"chapter:{pid}:{cid}"):
                continue
            if f"content/{pid}/narration/{cid}.json" in changed or f"animations/{pid}.py" in changed:
                self.state.reset(f"media:{pid}:{cid}")
                self.state.reset(f"review:{pid}:{cid}")
                redo.append(cid)
                self.media_step(pid, cid)
        return redo

    # ---------------------------------------------------------------- report

    def phase_times(self) -> list[tuple[str, float, int]]:
        """(phase, wall seconds, steps) over every recorded step, in the order phases first ran."""
        totals: dict[str, list] = {}
        for sid, e in self.state.steps.items():
            entry = totals.setdefault(phase(sid), [0.0, 0])
            entry[0] += e.get("wall_seconds", e.get("seconds", 0.0))
            entry[1] += 1
        return [(name, seconds, count) for name, (seconds, count) in totals.items()]

    def timing_summary(self, run_seconds: float | None = None) -> str:
        """One line per phase and the total, for the end of a command."""
        rows = self.phase_times()
        total = sum(seconds for _, seconds, _ in rows)
        width = max((len(name) for name, _, _ in rows), default=5)
        this_run = "" if run_seconds is None else f"; this run: {duration(run_seconds)}"
        lines = [f"time by phase (all runs{this_run}):"]
        lines += [f"  {name:<{width}}  {duration(seconds):>10}  ({count} step(s))" for name, seconds, count in rows]
        lines.append(f"  {'total':<{width}}  {duration(total):>10}")
        return "\n".join(lines)

    def report(self) -> Path:
        course = self.course_json()
        steps = self.state.steps
        lines = [
            f"# Factory report — {course.get('title', '')}",
            "",
            f"Language: {LANGUAGE_NAMES.get(course.get('language', 'en'))} · updated "
            f"{datetime.now().isoformat(timespec='minutes')}",
            "",
        ]
        try:
            outline = self.outline()
        except StepFailed:
            outline = {"parts": []}
        for part in outline["parts"]:
            pid = part["id"]
            lines += [
                f"## {pid} — {part['title']}",
                "",
                "| Chapter | Title | Built | Video | Visual review |",
                "|---|---|---|---|---|",
            ]
            for ch in part["chapters"]:
                cid = ch["id"]
                timing = self.course / "assets" / "captions" / pid / f"{cid}_timing.json"
                video = "—"
                if timing.exists() and (self.course / "assets" / "video" / pid / f"{cid}.mp4").exists():
                    t = json.loads(timing.read_text(encoding="utf-8"))
                    voice = "narrated" if t.get("narrated") else "silent"
                    video = f"{t['duration']:.0f} s, {voice}, {t.get('quality', '')}"
                review = self.course / "docs" / "reviews" / f"{cid}_frames.md"
                lines.append(
                    f"| {cid} | {ch['title']} | {'yes' if self.state.done(f'chapter:{pid}:{cid}') else 'no'} | "
                    f"{video} | {f'[notes](reviews/{cid}_frames.md)' if review.exists() else '—'} |"
                )
            lines.append("")
        if outline.get("open_questions"):
            lines += ["## Open questions (resolved with assumptions; see decisions.md)", ""]
            lines += [f"- {q}" for q in outline["open_questions"]] + [""]
        total_s = sum(e.get("wall_seconds", e.get("seconds", 0.0)) for e in steps.values())
        agent_s = sum(e.get("seconds", 0.0) for e in steps.values())
        total_pr = sum(e.get("premium_requests", 0.0) for e in steps.values())
        lines += [
            "## Time",
            "",
            f"{duration(total_s)} in total (agent {duration(agent_s)}) · {total_pr:g} premium requests",
            "",
            "| Phase | Steps | Minutes |",
            "|---|---|---|",
            *(f"| {name} | {count} | {seconds / 60:.1f} |" for name, seconds, count in self.phase_times()),
            "",
            "## Steps",
            "",
            f"{len(steps)} steps",
            "",
            "| Step | Status | Minutes | Agent minutes | Premium requests |",
            "|---|---|---|---|---|",
        ]
        for sid, e in steps.items():
            wall = e.get("wall_seconds", e.get("seconds", 0))
            lines.append(
                f"| {sid} | {e['status']} | {wall / 60:.1f} | {e.get('seconds', 0) / 60:.1f} | "
                f"{e.get('premium_requests', 0):g} |"
            )
        failed = [(sid, e) for sid, e in steps.items() if e["status"] == "failed"]
        for sid, e in failed:
            lines += ["", f"### Last failure: {sid}", "", "```text", tail(e.get("error", ""), 2500), "```"]
        path = self.course / REPORT_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path
