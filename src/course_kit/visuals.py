"""Offline Canva PNG imports with independent manifests for selective rendering."""

import hashlib
import io
import json
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

from course_kit.registry import project_root


def _directory(root, name):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,80}", name):
        raise ValueError("Use lowercase letters, digits, underscores or hyphens in the asset name.")
    directory = root / "assets" / "visuals" / "canva" / name
    if not directory.resolve().is_relative_to(root.resolve()):
        raise ValueError("Asset directory must be inside the course.")
    return directory


def _publish(path, data):
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        handle.write(data)
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def import_canva(root, name, source, design_id, page, rights):
    """Write immutable image bytes before atomically switching the asset manifest."""
    from PIL import Image

    if not re.fullmatch(r"[A-Za-z0-9_-]+", design_id) or page < 1 or not rights.strip():
        raise ValueError("Provide the design ID, positive page number and reuse rights.")
    data = source.read_bytes()
    with Image.open(io.BytesIO(data), formats=["PNG"]) as image:
        width, height = image.size
        image.verify()
    with Image.open(io.BytesIO(data), formats=["PNG"]) as image:
        image.load()
    digest = hashlib.sha256(data).hexdigest()
    directory = _directory(root, name)
    directory.mkdir(parents=True, exist_ok=True)
    metadata = {
        "provider": "canva",
        "design_id": design_id,
        "page": page,
        "width": width,
        "height": height,
        "sha256": digest,
        "rights": rights,
        "source": source.name,
    }
    _publish(directory / f"{digest}.png", data)
    manifest = directory / "manifest.json"
    _publish(manifest, (json.dumps(metadata, indent=2) + "\n").encode())
    return manifest


def canva_png(scene, name):
    """Verify the selected PNG and track only this design's inputs."""
    directory = _directory(project_root(), name)
    manifest = directory / "manifest.json"
    metadata = json.loads(manifest.read_text(encoding="utf-8"))
    digest = metadata.get("sha256", "")
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError(f"Invalid digest for {name}")
    path = directory / f"{digest}.png"
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Damaged Canva asset {name}. Import the export again.")
    scene.record_input(manifest)
    scene.record_input(path)
    return path


def cmd_import(args):
    try:
        print(import_canva(project_root(), args.name, args.png, args.design_id, args.page, args.rights))
    except (ValueError, OSError) as exc:
        print(f"Canva import failed. {exc}")
        return 1
    return 0


def add_parsers(sub):
    parser = sub.add_parser("import-canva", help="Import a Canva PNG for offline rendering")
    parser.add_argument("name")
    parser.add_argument("png", type=Path)
    parser.add_argument("--design-id", required=True)
    parser.add_argument("--page", type=int, default=1)
    parser.add_argument("--rights", required=True, help="Record the permitted reuse or license reference")
    parser.set_defaults(func=cmd_import)
