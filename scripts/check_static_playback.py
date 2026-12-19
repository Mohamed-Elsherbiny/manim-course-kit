"""Check static exports on two disposable loopback origins with the guest CI video."""

import json
import os
import re
import shutil
import ssl
import subprocess
import threading
import urllib.request
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError
from zipfile import ZipFile

from playwright.sync_api import sync_playwright

from course_kit.static_site import chapters, export
from course_kit.video.package import build_vtt


@contextmanager
def serve(root, tls=False):
    types = {".html": "text/html", ".vtt": "text/vtt", ".mp4": "video/mp4"}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = (root / self.path.lstrip("/")).resolve()
            if not path.is_relative_to(root) or not path.is_file() or path.suffix not in types:
                self.send_error(404)
                return
            data = path.read_bytes()
            match = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
            self.send_response(206 if match else 200)
            if match:
                start = int(match[1])
                end = min(int(match[2] or len(data)), len(data) - 1)
                self.send_header("Content-Range", f"bytes {start}-{end}/{len(data)}")
                data = data[start : end + 1]
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Type", types[path.suffix])
            self.end_headers()
            self.wfile.write(data)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        if tls:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(root.parent / "cert.pem", root.parent / "key.pem")
            server.socket = ctx.wrap_socket(server.socket, server_side=True)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            yield f"{'https' if tls else 'http'}://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


def fixture(root):
    course = root / "course"
    shutil.copytree(Path(__file__).resolve().parents[1] / "tests/fixture_course/content", course / "content")
    media = root / "objects"
    media.mkdir()
    for ch, _ in chapters(course):
        for path in (ch.video_path, ch.caption_path, ch.timing_path):
            path.parent.mkdir(parents=True, exist_ok=True)
        cues = [dict(cue=c.cue, text=c.text, start=i * 2, end=(i + 1) * 2) for i, c in enumerate(ch.narration)]
        timing = {
            "chapter_id": ch.id,
            "part_id": ch.part_id,
            "scene_class": ch.scene_class,
            "duration": 4,
            "narrated": False,
            "audio_sources": {},
            "cues": cues,
        }
        ch.timing_path.write_text(json.dumps(timing), encoding="utf-8")
        ch.caption_path.write_text(build_vtt(cues), encoding="utf-8")
        shutil.copyfile(os.environ["KIT_BROWSER_VIDEO"], ch.video_path)
        for path in (ch.video_path, ch.caption_path):
            shutil.copyfile(path, media / f"{ch.part_id}-{ch.id}{path.suffix}")
    args = "openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=127.0.0.1 -addext subjectAltName=IP:127.0.0.1"
    subprocess.run(
        [*args.split(), "-keyout", str(root / "key.pem"), "-out", str(root / "cert.pem")],
        check=True,
        stderr=subprocess.PIPE,
    )
    return course, media


def check_page(page, url, target):
    page.goto(url)
    video = page.locator("video").first
    video.evaluate("v => {v.muted=true; return v.play()}")
    page.wait_for_function("document.querySelector('video').currentTime > 0.1")
    video.evaluate("v => {v.pause(); v.currentTime=2.5}")
    page.wait_for_function("""() => {
        const v = document.querySelector('video');
        return !v.seeking && v.currentTime === 2.5 && v.textTracks[0].activeCues?.length > 0
    }""")
    assert "output" in video.evaluate("v => v.textTracks[0].activeCues[0].text").lower()
    target.unlink()
    page.reload()
    page.wait_for_function("document.querySelector('video').error !== null")
    assert "Welcome to the first fixture chapter" in page.locator("body").inner_text()


def run(root, page):
    course, media = fixture(root)
    public = root / "public"
    public.mkdir()
    context = ssl.create_default_context(cafile=str(root / "cert.pem"))
    opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=context))
    trust = patch.object(urllib.request, "_opener", opener)
    with serve(media, True) as base, serve(public) as site, trust:
        profile = {"provider": "external", "base": base}
        for mode in ("bundled", "external"):
            out = root / f"{mode}.zip"
            export(course, out, media=mode, profile=profile)
            with ZipFile(out) as archive:
                if mode == "external":
                    assert archive.namelist() == ["index.html"]
                archive.extractall(public / "project" / mode)
            target = media / "demo-D01.mp4" if mode == "external" else public / "project/bundled/media/1.mp4"
            check_page(page, f"{site}/project/{mode}/index.html", target)
        try:
            export(course, root / "missing.zip", media="external", profile=profile)
        except HTTPError as exc:
            assert exc.code == 404
        else:
            raise AssertionError("Missing video accepted")
        assert not (root / "missing.zip").exists()


def check_static():
    with TemporaryDirectory() as folder, sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("KIT_BROWSER_CHANNEL"))
        try:
            run(Path(folder), browser.new_page(ignore_https_errors=True))
        finally:
            browser.close()


if __name__ == "__main__":
    check_static()
