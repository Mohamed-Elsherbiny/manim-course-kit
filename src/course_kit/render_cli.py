"""``course-kit render`` / ``package`` / ``probe`` / ``frames``: Manim scenes to app-ready media.

Draft: 854x480 at 15 fps. Final: 1920x1080 at 30 fps. Manim writes to ``build/media``; the
packager writes ``assets/video/<part>/<chapter>.mp4``, ``assets/captions/<part>/<chapter>.vtt``
and ``<chapter>_timing.json``. Scenes for a part live in ``animations/<part>.py``.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from course_kit.registry import load_part, parts_if_in_course, project_root

QUALITY_FLAGS = {
    "draft": ["-r", "854,480", "--fps", "15"],
    "final": ["-r", "1920,1080", "--fps", "30"],
}


def render_scene(part_id: str, scene_class: str, quality: str) -> tuple[int, float]:
    root = project_root()
    cmd = [
        sys.executable,
        "-m",
        "manim",
        "render",
        *QUALITY_FLAGS[quality],
        "--media_dir",
        str(root / "build" / "media"),
        "--disable_caching",
        str(root / "animations" / f"{part_id}.py"),
        scene_class,
    ]
    env = {**os.environ, "PYTHONWARNINGS": "ignore::SyntaxWarning"}
    t0 = time.time()
    proc = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stdout[-4000:] + proc.stderr[-4000:])
    return proc.returncode, time.time() - t0


def _chapters(args, parser: argparse.ArgumentParser) -> list:
    part = load_part(args.part)
    if args.all:
        return list(part.chapters)
    if args.chapter:
        return [part.chapter(c) for c in args.chapter]
    parser.error("choose --chapter ID or --all")
    return []


def package(chapters: list, quality: str) -> bool:
    from course_kit.video.package import package_chapter

    report = [package_chapter(ch, quality) for ch in chapters]
    total = 0.0
    for r in report:
        print(json.dumps(r))
        total += r.get("duration_s") or 0.0
    print(f"total duration: {total:.1f} s ({total / 60:.1f} min)")
    return all(r["status"] == "ok" for r in report)


def cmd_render(args) -> int:
    chapters = _chapters(args, args.parser)
    failed = []
    for ch in chapters:
        code, dt = render_scene(args.part, ch.scene_class, args.quality)
        print(f"{ch.id} {ch.scene_class}: {'ok' if code == 0 else 'FAILED'} ({dt:.0f} s)", flush=True)
        if code:
            failed.append(ch.id)
    if not args.no_package:
        ok = [ch for ch in chapters if ch.id not in failed]
        if ok and not package(ok, args.quality):
            failed.append("packaging")
    if failed:
        print("failed:", ", ".join(failed))
    return 1 if failed else 0


def cmd_package(args) -> int:
    part = load_part(args.part)
    chapters = [part.chapter(c) for c in args.chapter] if args.chapter else list(part.chapters)
    return 0 if package(chapters, args.quality) else 1


def cmd_probe(args) -> int:
    from course_kit.video.package import probe

    print(json.dumps(probe(args.file.resolve()), indent=2))
    return 0


def cmd_frames(args) -> int:
    from course_kit.video.package import extract_frames

    for p in extract_frames(args.file.resolve(), args.times, project_root() / "build" / "frames"):
        print(p)
    return 0


def add_parsers(sub) -> None:
    parts = parts_if_in_course()
    first = parts[0] if parts else None
    p = sub.add_parser("render", help="render Manim scenes (draft or final), then package them into assets/")
    p.add_argument("--part", default=first, choices=parts or None)
    p.add_argument("--chapter", action="append", help="chapter ID (repeatable)")
    p.add_argument("--all", action="store_true", help="every chapter of the part")
    p.add_argument("--quality", choices=QUALITY_FLAGS, default="draft")
    p.add_argument("--no-package", action="store_true", help="skip packaging into assets/")
    p.set_defaults(func=cmd_render, parser=p)

    p = sub.add_parser("package", help="re-encode existing renders, write captions and verify them")
    p.add_argument("--part", default=first, choices=parts or None)
    p.add_argument("--chapter", action="append", help="chapter ID (repeatable); default all")
    p.add_argument("--quality", choices=QUALITY_FLAGS, default="draft")
    p.set_defaults(func=cmd_package)

    p = sub.add_parser("probe", help="print stream information for one video file")
    p.add_argument("file", type=Path)
    p.set_defaults(func=cmd_probe)

    p = sub.add_parser("frames", help="extract PNG frames at the given times to build/frames")
    p.add_argument("file", type=Path)
    p.add_argument("times", type=float, nargs="+")
    p.set_defaults(func=cmd_frames)
