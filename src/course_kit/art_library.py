"""Portable, immutable, rights-labelled artwork for guided lessons."""

import hashlib
import io
import json
import re
import tempfile
from pathlib import Path
from xml.etree import ElementTree

from course_kit.visuals import _publish, _svg


def describe(name, source, rights, fmt, data):
    if not name.strip() or not source.strip() or not rights.strip() or fmt not in ("png", "svg"):
        raise ValueError("Provide a title, source, permission to reuse and PNG or SVG artwork.")
    if not 0 < len(data) <= 8 * 1024**2:
        raise ValueError("Choose an image up to 8 MB.")
    if fmt == "png":
        from PIL import Image

        with Image.open(io.BytesIO(data), formats=["PNG"]) as image:
            size = list(image.size)
            image.verify()
    else:
        if b"<!" in data or b"<?" in data:
            raise ValueError("Use plain SVG geometry.")
        try:
            svg = ElementTree.fromstring(data.decode("utf-8"))
            size = [int(svg.attrib[key]) for key in ("width", "height")]
        except (ElementTree.ParseError, KeyError, ValueError) as exc:
            raise ValueError("Supply SVG with integer width and height.") from exc
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "art.svg"
            path.write_bytes(data)
            _svg(path, size)
    if min(size) < 1 or max(size) > 8192 or size[0] * size[1] > 16000000:
        raise ValueError("Use an illustration up to 16 megapixels and 8192 pixels per side.")
    return dict(name=name, source=source, rights=rights, format=fmt, size=size, sha256=hashlib.sha256(data).hexdigest())


def add(library, name, source, rights, fmt, data):
    meta = describe(name, source, rights, fmt, data)
    record = json.dumps(meta, ensure_ascii=False, sort_keys=True).encode()
    directory = library / hashlib.sha256(record).hexdigest()
    directory.mkdir(parents=True, exist_ok=True)
    if directory.is_symlink():
        raise ValueError("Use a regular library directory.")
    _publish(directory / f"art.{fmt}", data)
    _publish(directory / "manifest.json", record)
    return directory


def search(library, query):
    for path in sorted(library.glob("*/manifest.json")):
        if not re.fullmatch("[0-9a-f]{64}", path.parent.name) or path.is_symlink() or path.parent.is_symlink():
            continue
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != path.parent.name:
            continue
        meta = json.loads(raw)
        if query.casefold() in " ".join(meta[k] for k in ("name", "source", "rights")).casefold():
            yield path.parent, meta


def install(root, directory):
    raw = (directory / "manifest.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != directory.name:
        raise ValueError("Illustration metadata changed. Import it again.")
    meta = json.loads(raw)
    fmt = meta["format"]
    if fmt not in ("png", "svg"):
        raise ValueError("Unsupported artwork.")
    data = (directory / f"art.{fmt}").read_bytes()
    if meta != describe(meta["name"], meta["source"], meta["rights"], fmt, data):
        raise ValueError("Illustration changed. Import it again.")
    folder = root / "assets/visuals/local"
    folder.mkdir(parents=True, exist_ok=True)
    name = meta["sha256"]
    _publish(folder / f"{name}.{fmt}", data)
    _publish(folder / f"{name}.json", raw)
    return dict(
        id="figure",
        provider="local",
        asset=name,
        format=fmt,
        size=meta["size"],
        slot="right",
        anchor="center",
        motion="fade",
        fallback="error",
    )


def import_cached_design(root, library, name, artist):
    """Reuse an existing manual or connected Canva export with its provenance."""
    from course_kit.visuals import _directory

    if not artist.strip():
        raise ValueError("Provide the original artist or attribution.")
    directory = _directory(root, name)
    manifest = directory / "manifest.json"
    if manifest.is_symlink() or directory.is_symlink():
        raise ValueError("Choose a regular design cache.")
    meta = json.loads(manifest.read_text(encoding="utf-8"))
    digest = meta["sha256"]
    if meta["provider"] != "canva" or not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("Invalid cached Canva export.")
    png = directory / f"{digest}.png"
    if png.is_symlink() or png.stat().st_size > 8 * 1024**2:
        raise ValueError("Choose a regular PNG up to 8 MB.")
    data = png.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Cached Canva export changed. Import it again.")
    source = f"{artist.strip()} · Canva {meta['design_id']} · page {meta['page']}"
    if meta.get("revision") is not None:
        source += f" · revision {meta['revision']}"
    return add(library, name, source, meta["rights"], "png", data)
