"""``course-kit check``: is this machine ready for the app, the tests, Manim renders and narration?

Exit status 0 when the runtime requirements are met (render and narration tools are reported
but optional for running the app). Course-specific runtime modules come from
``runtime_modules`` in ``content/course.json``.
"""

from __future__ import annotations

import importlib
import platform
import shutil
import subprocess
import sys

from course_kit.registry import load_course, project_root

RUNTIME = ["numpy", "scipy", "streamlit"]
RENDER = ["manim", "av", "manimpango", "cairo"]
DEV = ["pytest", "ruff"]
NARRATION = ["kokoro", "misaki", "torch", "transformers", "spacy", "espeakng-loader"]


def version(mod: str) -> str | None:
    try:
        m = importlib.import_module(mod)
    except Exception:  # noqa: BLE001
        return None
    return getattr(m, "__version__", getattr(m, "version", "installed"))


def tool(name: str, args: list[str]) -> str | None:
    path = shutil.which(name)
    if not path:
        return None
    try:
        out = subprocess.run([path, *args], capture_output=True, text=True, timeout=30)
        first = (out.stdout or out.stderr).strip().splitlines()
        return f"{path} ({first[0][:70] if first else 'found'})"
    except Exception:  # noqa: BLE001
        return path


def cmd_check(args) -> int:
    ok = True
    runtime = [*RUNTIME, *(m for m in load_course().runtime_modules if m not in RUNTIME)]
    print(f"Python      {sys.version.split()[0]} on {platform.system()} {platform.release()}")
    if sys.version_info[:2] != (3, 12):
        print("  note: the project is tested with Python 3.12")
    for group, mods, required in (("runtime", runtime, True), ("render", RENDER, False), ("dev", DEV, False)):
        print(f"[{group}]")
        for m in mods:
            v = version(m)
            print(f"  {m:<11} {v or 'MISSING'}")
            if v is None and required:
                ok = False
    print("[system tools for rendering]")
    tex = tool("latex", ["--version"])
    dvisvgm = tool("dvisvgm", ["--version"])
    ffmpeg = tool("ffmpeg", ["-version"])
    print(f"  latex       {tex or 'MISSING (needed for MathTex)'}")
    print(f"  dvisvgm     {dvisvgm or 'MISSING (needed for MathTex)'}")
    print(f"  ffmpeg      {ffmpeg or 'not found (optional: PyAV bundles FFmpeg libraries)'}")
    try:
        import manimpango

        fonts = manimpango.list_fonts()
        print(f"  font Arial  {'available' if 'Arial' in fonts else 'NOT FOUND (Pango will substitute)'}")
    except Exception:  # noqa: BLE001
        pass
    try:
        import av

        codecs = av.codecs_available
        print(f"  libx264     {'available' if 'libx264' in codecs else 'MISSING'}")
        print(f"  aac         {'available' if 'aac' in codecs else 'MISSING'}")
    except Exception:  # noqa: BLE001
        pass
    narration()
    print("result:", "OK" if ok else "runtime requirements missing")
    return 0 if ok else 1


def narration() -> None:
    """Optional offline narration tools (package metadata and files only: torch is not imported)."""
    import importlib.metadata as md

    from course_kit.narration import kokoro_engine, tts

    root = project_root()
    print("[narration (optional): uv sync --group narration; course-kit narrate setup]")
    for pkg in NARRATION:
        try:
            print(f"  {pkg:<15} {md.version(pkg)}")
        except md.PackageNotFoundError:
            print(f"  {pkg:<15} not installed")
    settings = tts.TTSSettings.load(root)
    directory = kokoro_engine.model_dir(root)
    files = [directory / n for n in kokoro_engine.asset_files(settings)]
    if settings.spacy_model:
        files.append(kokoro_engine.spacy_wheel(settings, directory))
    missing = [p.name for p in files if not p.exists()]
    print(f"  model assets    {'present in ' + str(directory) if not missing else 'missing: ' + ', '.join(missing)}")
    print(f"  voice           {settings.voice} · speed {settings.speed} · {settings.model_label}")
    if shutil.which("nvidia-smi"):
        print("  GPU             NVIDIA driver found (CUDA used when usable; CPU otherwise)")


def add_parsers(sub) -> None:
    p = sub.add_parser("check", help="report packages, LaTeX, codecs, fonts and narration assets")
    p.set_defaults(func=cmd_check)
