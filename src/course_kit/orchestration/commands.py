"""Argument vectors for the planned tools: the course's own command line, never a shell string.

A course with its own environment (``pyproject.toml`` and ``uv.lock``) runs ``uv run --frozen
[--group G] course-kit ...`` in its folder, so scenes, data generators and the speech stack use
the course's packages. A course without one (the test fixture) runs this interpreter's
``python -m course_kit.cli``. The factory always runs from this environment (it needs the
``factory`` extra), as ``course-kit build`` does.
"""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path

# Tool -> optional dependency group of the course that the command needs.
_GROUPS = {
    "narration_generate": "narration",
    "narration_setup": "narration",
    "render_chapters": "render",
    "package_videos": "render",
    "extract_frames": "render",
    "video_probe": "render",
}


def _chapter_args(args: dict, all_flag: bool) -> list[str]:
    chapters = list(args.get("chapters") or [])
    if chapters:
        return [x for c in chapters for x in ("--chapter", c)]
    return ["--all"] if all_flag else []


def _cli_args(tool: str, a: dict, root: Path) -> list[str]:
    if tool == "write_scripts":
        return ["scripts", *(["--part", a["part"]] if a.get("part") else [])]
    if tool == "narration_generate":
        argv = ["narrate", "generate", "--part", a["part"], *_chapter_args(a, True)]
        argv += [x for c in a.get("cues") or [] for x in ("--cue", c)]
        return argv + (["--overwrite-recordings"] if a.get("overwrite_recordings") else [])
    if tool == "narration_setup":
        return ["narrate", "setup"]
    if tool == "narration_lexicon":
        return ["narrate", "lexicon"]
    if tool == "render_chapters":
        return ["render", "--part", a["part"], *_chapter_args(a, True), "--quality", a.get("quality") or "draft"]
    if tool == "package_videos":
        return ["package", "--part", a["part"], *_chapter_args(a, False), "--quality", a.get("quality") or "draft"]
    if tool == "extract_frames":
        return ["frames", a["file"], *a["times"]]
    if tool == "video_probe":
        return ["probe", a["file"]]
    if tool == "environment_check":
        return ["check"]
    if tool == "factory_progress":
        return ["progress", "--course", str(root)]
    if tool == "factory_build":
        argv = ["build", "--course", str(root), "--quality", a.get("quality") or "draft"]
        return argv + (["--limit", str(a["limit"])] if a.get("limit") is not None else [])
    raise KeyError(tool)


EXECUTABLE = frozenset(
    {
        "write_scripts",
        "narration_generate",
        "narration_setup",
        "narration_lexicon",
        "render_chapters",
        "package_videos",
        "extract_frames",
        "video_probe",
        "environment_check",
        "factory_progress",
        "factory_build",
    }
)


def course_groups(root: Path) -> set[str]:
    try:
        data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    return set(data.get("dependency-groups", {}))


def has_own_environment(root: Path) -> bool:
    return (root / "pyproject.toml").is_file() and (root / "uv.lock").is_file()


def environment(root: Path) -> dict[str, str]:
    """The factory's subprocess environment with the course root made explicit."""
    from course_kit.factory.pipeline import subprocess_env

    return {**subprocess_env(), "COURSE_ROOT": str(root)}


def command_for(root: Path, tool: str, arguments: dict) -> tuple[list[str], Path, dict[str, str]]:
    """``(argv, cwd, env)`` running ``tool`` with ``arguments`` (already validated) on the course at ``root``."""
    if tool not in EXECUTABLE:
        raise KeyError(f"{tool!r} has no command")
    cli = _cli_args(tool, arguments, root)
    if tool == "factory_build" or not has_own_environment(root):
        argv = [sys.executable, "-m", "course_kit.cli", *cli]
    else:
        group = _GROUPS.get(tool)
        groups = ["--group", group] if group and group in course_groups(root) else []
        argv = ["uv", "run", "--frozen", *groups, "course-kit", *cli]
    env = environment(root)
    if tool == "factory_build":
        env.pop("COURSE_ROOT", None)
    return argv, root, env


def describe(argv: list[str]) -> str:
    return " ".join(a if a and not any(c.isspace() for c in a) else f'"{a}"' for a in argv)


__all__ = ["EXECUTABLE", "command_for", "course_groups", "describe", "environment", "has_own_environment"]
