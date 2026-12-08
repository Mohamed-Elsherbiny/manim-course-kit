"""Render inputs: the files a scene's video depends on, recorded in its timing file (standard library only).

``NarratedScene`` writes ``"inputs": {"format": 1, "engine": ..., "files": {path: sha256}}`` into the
timing JSON: the scene module, every Python module under the course root that the render imported
(outside ``.venv``, ``build`` and installed packages), and every file the scene declared with
``record_input``. :func:`changed_inputs` tells which of them differ now, so a video can be reported
stale after an edit to its scene, the course's numerical core or a dataset. Timing files written
before this existed have no ``inputs``: their videos stay "present" (freshness unknown).
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from pathlib import Path

INPUTS_FORMAT = 1
_EXCLUDED = (".venv", "build", "site-packages", "__pycache__")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _relative(root: Path, path: str | Path) -> str | None:
    try:
        resolved = Path(path).resolve()
    except (OSError, ValueError):
        return None
    if not resolved.is_relative_to(root) or not resolved.is_file():
        return None
    rel = resolved.relative_to(root)
    if any(part in _EXCLUDED for part in rel.parts):
        return None
    return rel.as_posix()


def render_inputs(root: Path, module_files: Iterable[str | Path], recorded: Iterable[str | Path] = ()) -> dict:
    """The ``inputs`` block for a render of a course at ``root``."""
    import course_kit

    root = Path(root).resolve()
    files: dict[str, str] = {}
    for path in [*module_files, *recorded]:
        if not path:
            continue
        candidate = Path(path) if Path(path).is_absolute() else root / path
        rel = _relative(root, candidate)
        if rel is not None:
            files[rel] = _sha256(root / rel)
    return {"format": INPUTS_FORMAT, "engine": course_kit.__version__, "files": dict(sorted(files.items()))}


def changed_inputs(root: Path, inputs: object) -> list[str] | None:
    """Recorded input files that changed or disappeared since the render (``None``: no usable record)."""
    if (
        not isinstance(inputs, dict)
        or inputs.get("format") != INPUTS_FORMAT
        or not isinstance(inputs.get("files"), dict)
    ):
        return None
    changed = []
    for rel, digest in inputs["files"].items():
        path = Path(root) / rel
        if not path.is_file():
            changed.append(f"{rel} (removed)")
        elif _sha256(path) != digest:
            changed.append(rel)
    return changed
