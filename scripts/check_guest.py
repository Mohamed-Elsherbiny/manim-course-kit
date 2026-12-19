"""Rehearse the deployed revision and media probe on a temporary Streamlit server."""

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

from course_kit.recovery import smoke


def check():
    with tempfile.TemporaryDirectory() as tmp:
        root = shutil.copytree(Path(__file__).resolve().parents[1] / "tests/fixture_course", Path(tmp) / "course")
        video = root / "assets/video/demo/D01.mp4"
        captions = root / "assets/captions/demo/D01.vtt"
        video.parent.mkdir(parents=True)
        captions.parent.mkdir(parents=True)
        shutil.copyfile(os.environ["KIT_BROWSER_VIDEO"], video)
        captions.write_text("WEBVTT\n\n00:00:00.000 --> 00:00:03.500\nFirst chapter\n", encoding="utf-8")

        def git(*args):
            return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

        git("init", "-q")
        git("add", ".")
        git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", "fixture")
        revision = git("rev-parse", "HEAD")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        env = dict(
            os.environ, COURSE_SHOW_REVISION="1", COURSE_ROOT=str(root), STREAMLIT_BROWSER_GATHER_USAGE_STATS="false"
        )
        proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                "app.py",
                "--server.headless=true",
                "--server.address=127.0.0.1",
                f"--server.port={port}",
            ],
            env=env,
            cwd=root,
        )
        try:
            for _ in range(60):
                try:
                    with urlopen(url + "/_stcore/health", timeout=1) as response:
                        if response.status == 200:
                            break
                except OSError:
                    time.sleep(0.2)
            else:
                raise RuntimeError("Streamlit did not start")
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel=os.getenv("KIT_BROWSER_CHANNEL"))
                page = browser.new_page(viewport={"width": 1440, "height": 920})
                try:
                    report = smoke(page, url, revision, "1. First Chapter")
                except Exception:
                    print(page.locator("body").inner_text()[:1800])
                    raise
                assert report["revision"] == revision
                print("Verified guest playback, captions, midpoint seek and revision", revision)
                browser.close()
        finally:
            proc.terminate()
            proc.wait(timeout=15)


if __name__ == "__main__":
    check()
    if os.getenv("KIT_BROWSER_CHANNEL") == "chrome" and sys.platform == "linux":
        from check_static_playback import check_static

        check_static()
