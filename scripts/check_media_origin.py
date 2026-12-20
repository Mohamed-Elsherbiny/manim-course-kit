"""Read-only preflight of an existing trusted course media origin."""

import argparse
import json
from http.client import HTTPException
from pathlib import Path
from urllib.request import Request, urlopen

from course_kit.distribution import media_urls, verify
from course_kit.static_site import chapters


def check_object(path, url, opener=urlopen):
    """Reuse the production range and hash checks, then sample the middle and end."""
    verify(path, url, opener=opener)
    size = path.stat().st_size
    with path.open("rb") as stream:
        for start in sorted({size // 2, max(0, size - 4096)}):
            end = min(start + 4095, size - 1)
            request = Request(url, headers={"Range": f"bytes={start}-{end}"})
            stream.seek(start)
            with opener(request, timeout=15) as response:
                expected = f"bytes {start}-{end}/{size}"
                if response.status != 206 or response.headers.get("Content-Range") != expected:
                    raise ValueError("Invalid seek range")
                length = end - start + 1
                if response.read(length + 1) != stream.read(length):
                    raise ValueError("Incorrect seek bytes")
    return size


def plan(root, profile):
    items = []
    used = set()
    for ch, _ in chapters(root):
        urls = media_urls(profile, ch)
        for path, url in zip((ch.video_path, ch.caption_path), urls, strict=True):
            if url in used or not path.is_file() or path.stat().st_size < 2:
                raise ValueError("Missing, short or duplicate media")
            used.add(url)
            items.append((path, url))
    if not items:
        raise ValueError("No media")
    return items


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("course", type=Path)
    parser.add_argument("profile", type=Path)
    parser.add_argument("--verify", action="store_true", help="Download all listed media. Bandwidth fees may apply.")
    args = parser.parse_args()
    try:
        items = plan(args.course, json.loads(args.profile.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        print("Check the course, media files and public profile.")
        return 2
    total = sum(path.stat().st_size for path, _ in items)
    print(f"{len(items)} objects, {total} bytes plus range requests. No uploads.")
    if not args.verify:
        print("Local inventory only. Add --verify for a full download and seek checks.")
        return 0
    failed = 0
    for i, (path, url) in enumerate(items, 1):
        try:
            check_object(path, url)
        except (OSError, ValueError, HTTPException):
            failed += 1
            print(f"Object {i} ({path.suffix}) failed transfer, digest or seek checks.")
    print(f"{len(items) - failed}/{len(items)} verified.")
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
