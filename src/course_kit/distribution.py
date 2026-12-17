"""Media integrity probes for trusted author-supplied locations and offline lesson bundles."""

import hashlib
import html
import json
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZIP_DEFLATED, ZipFile

from course_kit.authoring.artifacts import captions_match, read_timing, timing_mismatches
from course_kit.registry import load_part, project_root


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def verify(path, url, opener=urllib.request.urlopen):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Use a trusted HTTPS object URL")
    size = path.stat().st_size
    with opener(urllib.request.Request(url, headers={"Range": "bytes=0-1"}), timeout=15) as result:
        with path.open("rb") as f:
            if (
                result.status != 206
                or result.headers.get("Content-Range") != f"bytes 0-1/{size}"
                or result.read(3) != f.read(2)
            ):
                raise ValueError("Range playback failed")
    with opener(url, timeout=30) as result:
        h = hashlib.sha256()
        remaining = size
        while remaining:
            chunk = result.read(min(remaining, 1024 * 1024))
            if not chunk:
                raise ValueError("Truncated media")
            h.update(chunk)
            remaining -= len(chunk)
        if result.read(1) or h.hexdigest() != digest(path):
            raise ValueError("Media hash mismatch")


def bundle(ch, out, video_url=None, caption_url=None):
    timing = read_timing(ch.timing_path)
    if timing_mismatches(ch, timing) or not captions_match(ch, timing) or not ch.video_path.stat().st_size:
        raise ValueError("Repackage the lesson before distribution")
    if video_url or caption_url:
        if not (video_url and caption_url):
            raise ValueError("Provide both public object URLs")
        verify(ch.video_path, video_url)
        verify(ch.caption_path, caption_url)
    files = {"lesson.mp4": ch.video_path, "captions.vtt": ch.caption_path}
    title = html.escape(ch.title)
    with ZipFile(out, "x", compression=ZIP_DEFLATED) as z:
        for name, path in files.items():
            z.write(path, name)
        z.writestr("checksums.json", json.dumps({n: digest(p) for n, p in files.items()}))
        z.writestr(
            "index.html",
            f"""<!doctype html><meta charset="utf-8"><title>{title}</title>
<h1>{title}</h1><video controls style="max-width:100%" src="lesson.mp4">
<track kind="captions" src="captions.vtt" default></video>
<p>{html.escape(ch.transcript_text)}</p>""",
        )


def command(args):
    chapter = load_part(args.part, project_root()).chapter(args.chapter)
    bundle(chapter, args.out, args.video_url, args.caption_url)
    return 0


def add_parsers(sub):
    p = sub.add_parser("bundle", help="Verify media and create a static lesson ZIP")
    for arg in ("part", "chapter", "out"):
        p.add_argument("--" + arg, required=True, type=Path if arg == "out" else str)
    p.add_argument("--video-url")
    p.add_argument("--caption-url")
    p.set_defaults(func=command)
