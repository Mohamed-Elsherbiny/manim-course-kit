"""Atomic file writes: a temporary file in the target's folder, flushed and synced, then ``os.replace``.

An interrupted write leaves either the previous file or the new one, never a partial file. The bytes
written are exactly those of ``Path.write_text(text, encoding=..., newline=...)``.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path


def _replace(tmp: Path, target: Path) -> None:
    try:
        os.chmod(tmp, target.stat().st_mode)
    except OSError:
        pass
    os.replace(tmp, target)


def write_bytes_atomic(path: Path, data: bytes) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp = Path(name)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        _replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def write_text_atomic(path: Path, text: str, *, encoding: str = "utf-8", newline: str | None = None) -> None:
    """Like ``path.write_text(text, encoding=encoding, newline=newline)``, atomically."""
    if newline is not None and newline != "":
        text = text.replace("\n", newline)
    elif newline is None and os.linesep != "\n":
        text = text.replace("\n", os.linesep)
    write_bytes_atomic(path, text.encode(encoding))


def copy_atomic(src: Path, dst: Path) -> None:
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=dst.parent, prefix=f".{dst.name}.", suffix=".tmp")
    os.close(fd)
    tmp = Path(name)
    try:
        shutil.copyfile(src, tmp)
        _replace(tmp, dst)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
