"""Media integrity probes for trusted author-supplied locations and offline lesson bundles."""

import hashlib
import html
import json
import re
import urllib.request
from pathlib import Path
from urllib.parse import quote, urlsplit
from zipfile import ZIP_DEFLATED, ZipFile

from course_kit.authoring.artifacts import captions_match, read_timing, timing_mismatches
from course_kit.registry import load_part, project_root


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def media_urls(config, chapter):
    """Expand a public storage profile to the two object URLs for one chapter."""

    def field(name):
        value = config.get(name)
        if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*", value):
            raise ValueError(f"Invalid media field {name}")
        return value

    provider = field("provider")
    if provider == "github":
        base = f"https://github.com/{field('owner')}/{field('repository')}/releases/download/{field('tag')}"
    elif provider == "supabase":
        base = f"https://{field('project')}.supabase.co/storage/v1/object/public/{field('bucket')}"
    elif provider in {"s3", "external"}:
        base = config["base"].rstrip("/")
        url = urlsplit(base)
        if (
            url.scheme != "https"
            or not url.hostname
            or url.username is not None
            or url.password is not None
            or url.query
            or url.fragment
        ):
            raise ValueError("Provide a public HTTPS base URL without credentials")
        if provider == "s3":
            base += "/" + field("bucket")
    else:
        raise ValueError("Unknown storage provider")
    name = quote(f"{chapter.part_id}-{chapter.id}", safe="")
    return base + "/" + name + ".mp4", base + "/" + name + ".vtt"


def verify(path, url, opener=urllib.request.urlopen):
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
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
    if args.storage:
        if args.video_url or args.caption_url:
            raise ValueError("Select either a profile or explicit URLs")
        video, captions = media_urls(json.loads(args.storage.read_text(encoding="utf-8")), chapter)
    else:
        video, captions = args.video_url, args.caption_url
    bundle(chapter, args.out, video, captions)
    return 0


def add_parsers(sub):
    p = sub.add_parser("bundle", help="Verify media and create a static lesson ZIP")
    for arg in ("part", "chapter", "out"):
        p.add_argument("--" + arg, required=True, type=Path if arg == "out" else str)
    p.add_argument("--storage", type=Path, help="Public storage profile JSON")
    p.add_argument("--video-url")
    p.add_argument("--caption-url")
    p.set_defaults(func=command)
