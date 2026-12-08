"""Run an existing course's checks against this course-kit checkout (or another candidate checkout).

    uv run python scripts/check_downstream.py ..\\sysID_course
    uv run python scripts/check_downstream.py ..\\sysID_course --contracts-only
    uv run python scripts/check_downstream.py ..\\sysID_course --candidate C:\\path\\to\\course-kit-worktree

For each course:

1. **Engine identity.** The course environment must import ``course_kit`` from the candidate. When the
   course's own (editable) dependency points elsewhere, the candidate is layered on top for this run
   only (``uv run --with-editable``); the course's ``pyproject.toml`` and ``uv.lock`` are never edited.
2. **Engine contracts** on the course's real files (no rendering, no speech synthesis):
   ``course-kit validate`` reports nothing, every committed ``*_script.md`` equals what the engine
   generates, every packaged caption file equals the captions rebuilt from its timing file, timing
   files list the narration cues, and no synthesized cue audio is stale. The comparisons are those of
   ``course_kit.authoring.artifacts`` (shared with ``list_artifacts``), so the candidate must contain
   that module (course-kit with the Phase 2 authoring services or later).
3. **The course's own checks** (skipped with ``--contracts-only``): pytest, ruff check, ruff format --check.

Every ``uv`` call uses ``--frozen``, so a lockfile that lags behind engine metadata is not rewritten.
The run fails if it changed the course (see :func:`snapshot`: Git status, the content of files
that were already modified or untracked, ``uv.lock``, and ignored media under ``assets/``).
Exit status: 0 when every check passed, 1 otherwise, 2 for usage errors.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

CHECKOUT = Path(__file__).resolve().parents[1]
# Timing differences that are engine-contract failures (see course_kit.authoring.artifacts.timing_mismatches).
CONTRACT_TIMING_CODES = {"keys", "cues"}
# uv reports on stderr, which is merged with stdout: results are tagged lines.
ENGINE_TAG, REPORT_TAG = "course-kit-engine: ", "course-kit-contracts: "


def say(message: str) -> None:
    print(message, flush=True)


def tagged(output: str, tag: str) -> str | None:
    lines = [line[len(tag) :] for line in output.splitlines() if line.startswith(tag)]
    return lines[-1].strip() if lines else None


# --------------------------------------------------------------------------- run inside the course environment


def contract_problems(root: Path) -> tuple[list[str], dict]:
    """Engine-contract problems for the course at ``root`` and a summary of what was compared.

    The comparisons are :mod:`course_kit.authoring.artifacts`, shared with ``list_artifacts``. The gate
    fails only on engine-contract drift (a script or caption file the engine would write differently,
    timing files without the required keys or cues, stale synthesized audio), not on the extra
    freshness evidence ``list_artifacts`` reports (narration text or audio changed since a render).
    """
    from course_kit.authoring import artifacts
    from course_kit.registry import available_parts, load_part
    from course_kit.validate import validate_course

    problems = [f"validate: {p}" for p in validate_course(root)]
    settings, lexicon, problem = artifacts.narration_inputs(root)
    if problem:
        problems.append(problem)
    summary = {"chapters": 0, "scripts_compared": 0, "captions_compared": 0, "audio": {}}
    for part_id in available_parts(root):
        for ch in load_part(part_id, root).chapters:
            summary["chapters"] += 1
            script = artifacts.script_status(ch)
            summary["scripts_compared"] += script.status != "missing"
            if script.status == "stale":
                problems.append(f"{ch.id}: {ch.transcript_path.name} differs from the generated script")
            if ch.timing_path.exists():
                try:
                    timing = artifacts.read_timing(ch.timing_path)
                except ValueError as exc:
                    problems.append(f"{ch.id}: {ch.timing_path.name} cannot be read ({exc})")
                    timing = None
                if timing is not None:
                    for m in artifacts.timing_mismatches(ch, timing):
                        if m.code in CONTRACT_TIMING_CODES:
                            problems.append(f"{ch.id}: {m.message}")
                    if ch.caption_path.exists():
                        summary["captions_compared"] += 1
                        if not artifacts.captions_match(ch, timing):
                            problems.append(
                                f"{ch.id}: {ch.caption_path.name} differs from captions rebuilt from timing"
                            )
            for audio in artifacts.audio_statuses(ch, settings, lexicon, problem):
                summary["audio"][audio.status] = summary["audio"].get(audio.status, 0) + 1
                if audio.status == "stale":
                    cue_id = f"{ch.part_id}/{ch.id}/{audio.cue}"
                    problems.append(f"{cue_id}: audio is stale (cache key or narration text changed)")
    return problems, summary


def inner_main(root: Path) -> int:
    import course_kit

    problems, summary = contract_problems(root)
    engine = str(Path(course_kit.__file__).resolve())
    print(REPORT_TAG + json.dumps({"engine": engine, "summary": summary, "problems": problems}))
    return 0


# --------------------------------------------------------------------------- run from the course-kit checkout


def _env() -> dict[str, str]:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "NO_COLOR": "1"}
    env.pop("VIRTUAL_ENV", None)  # let uv select the course's environment
    env.pop("COURSE_ROOT", None)
    env.setdefault("UV_NATIVE_TLS", "1")
    return env


def _run(cmd: list[str], cwd: Path, timeout: float = 3600) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            cmd,
            cwd=cwd,
            env=_env(),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        return 127, str(exc)
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {timeout} s"
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "missing"


def _git_paths(course: Path, command: str, *args: str) -> list[str]:
    code, out = _run(["git", command, "-z", *args], course, 300)
    return sorted(p for p in out.split("\0") if p) if code == 0 else []


def snapshot(course: Path) -> dict:
    """What must be identical after a run, without touching the course.

    Git status catches changes to clean tracked files, but not further edits to files that were
    already modified or untracked, nor changes to ignored media. So the snapshot also holds the
    content hash of every modified or untracked file, the hash of ``uv.lock`` and the size and
    modification time (not the content) of ignored files under ``assets/`` (packaged videos, cue audio).
    """
    _, status = _run(["git", "status", "--porcelain=v1", "--untracked-files=all"], course, 120)
    changed = _git_paths(course, "ls-files", "--modified", "--others", "--exclude-standard")
    media = _git_paths(course, "ls-files", "--others", "--ignored", "--exclude-standard", "--", "assets")
    stats = {}
    for rel in media:
        st = (course / rel).stat()
        stats[rel] = [st.st_size, st.st_mtime_ns]
    return {
        "status": status,
        "files": {rel: _sha256(course / rel) for rel in changed},
        "lock": _sha256(course / "uv.lock"),
        "media": stats,
    }


def snapshot_changes(before: dict, after: dict) -> list[str]:
    """Human-readable differences between two snapshots (empty when nothing changed)."""
    problems = []
    if before["status"] != after["status"]:
        problems.append("git status changed")
    if before["lock"] != after["lock"]:
        problems.append("uv.lock changed")
    for kind, label in (("files", "file"), ("media", "media file")):
        b, a = before[kind], after[kind]
        problems += [f"{label} changed: {p}" for p in sorted(b) if a.get(p) != b[p]]
        problems += [f"new {label}: {p}" for p in sorted(set(a) - set(b))]
    return problems


def _engine_file(uv: list[str], course: Path) -> tuple[Path | None, str]:
    probe = f"import course_kit; print({ENGINE_TAG!r} + course_kit.__file__)"
    code, out = _run([*uv, "python", "-c", probe], course, 1800)
    path = tagged(out, ENGINE_TAG)
    return (Path(path).resolve() if code == 0 and path else None), out


def check_course(course: Path, candidate: Path, contracts_only: bool) -> bool:
    say(f"== {course}")
    if not (course / "content" / "course.json").is_file() or not (course / "pyproject.toml").is_file():
        say("  FAIL not a course (content/course.json and pyproject.toml are required)")
        return False
    before = snapshot(course)
    say(
        f"  protected  {len(before['files'])} modified or untracked file(s) hashed, "
        f"{len(before['media'])} ignored media file(s) under assets/ tracked by size and time"
    )
    expected = (candidate / "src" / "course_kit" / "__init__.py").resolve()
    uv = ["uv", "run", "--frozen"]
    engine, out = _engine_file(uv, course)
    if engine != expected:
        say(f"  note: the course environment uses {engine or 'no course_kit'}; layering the candidate for this run")
        uv += ["--with-editable", str(candidate)]
        engine, out = _engine_file(uv, course)
    if engine != expected:
        say(f"  FAIL course_kit resolves to {engine}, expected {expected}\n{out[-2000:]}")
        return False
    say(f"  engine     {engine.parent}")
    ok = True

    code, out = _run([*uv, "python", str(Path(__file__).resolve()), "--inner"], course, 1800)
    try:
        report = json.loads(tagged(out, REPORT_TAG) or "")
    except ValueError:
        report = None
    if code != 0 or report is None or Path(report["engine"]) != expected:
        say(f"  FAIL engine contracts could not run with the candidate\n{out[-3000:]}")
        ok = False
    else:
        s = report["summary"]
        audio = ", ".join(f"{k} {v}" for k, v in sorted(s["audio"].items())) or "no cues"
        say(
            f"  contracts  {s['chapters']} chapters, {s['scripts_compared']} scripts and "
            f"{s['captions_compared']} caption files compared, audio: {audio}"
        )
        for p in report["problems"]:
            say(f"  FAIL {p}")
        ok &= not report["problems"]

    if not contracts_only:
        for name, cmd in (
            ("pytest", ["pytest", "-p", "no:cacheprovider"]),
            ("ruff check", ["ruff", "check", "."]),
            ("ruff format", ["ruff", "format", "--check", "."]),
        ):
            t0 = time.time()
            code, out = _run([*uv, *cmd], course)
            lines = out.strip().splitlines()
            summary = [ln for ln in lines if re.search(r"\b\d+ (passed|failed|errors?)\b|no tests ran", ln)]
            last = (summary or lines or [""])[-1].strip("= ")
            say(f"  {'ok  ' if code == 0 else 'FAIL'} {name:<11} {last} ({time.time() - t0:.0f} s)")
            if code != 0:
                say(out[-4000:])
            ok &= code == 0

    changes = snapshot_changes(before, snapshot(course))
    for change in changes:
        say(f"  FAIL the run changed the course: {change}")
    ok &= not changes
    say(f"  {'PASSED' if ok else 'FAILED'}")
    return ok


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("courses", nargs="*", type=Path, help="course folders (each with content/course.json)")
    ap.add_argument("--candidate", type=Path, default=CHECKOUT, help="course-kit checkout to test (default: this one)")
    ap.add_argument("--contracts-only", action="store_true", help="skip the course's own pytest and ruff")
    ap.add_argument("--inner", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    if args.inner:
        return inner_main(Path.cwd().resolve())
    if not args.courses:
        ap.error("give at least one course folder, for example ..\\sysID_course")
    candidate = args.candidate.resolve()
    if not (candidate / "src" / "course_kit" / "__init__.py").is_file():
        ap.error(f"{candidate} is not a course-kit checkout")
    results = [check_course(c.resolve(), candidate, args.contracts_only) for c in args.courses]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
