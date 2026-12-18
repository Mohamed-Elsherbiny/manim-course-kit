"""Operator tools for local SQLite recovery and guest deployment smoke checks."""

import json
import re
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from course_kit.classroom.service import Database
from course_kit.deploy_cli import app_url
from course_kit.distribution import digest
from course_kit.registry import project_root


def snapshot(source, target, expected=None):
    if not source.is_file() or source.stat().st_size == 0:
        raise ValueError("Missing SQLite source")
    if expected and digest(source) != expected:
        raise ValueError("Backup digest mismatch")
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src:
        if src.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or Database._version(src) == 0:
            raise ValueError("Invalid classroom database")
        with target.open("xb"):
            pass
        try:
            target.chmod(0o600)
            with closing(sqlite3.connect(target)) as dst:
                src.backup(dst)
                if dst.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise ValueError("Invalid snapshot")
            if expected and digest(source) != expected:
                raise ValueError("Backup changed")
        except BaseException:
            target.unlink(missing_ok=True)
            raise
    print("SQLite snapshot SHA256", digest(target))
    return 0


def smoke(page, url, revision, chapter):
    page.goto(url, wait_until="domcontentloaded")
    page.get_by_text(f"Revision {revision}", exact=True).wait_for(timeout=60000)
    page.locator('[data-testid="stSidebar"]').get_by_text(chapter, exact=True).click()
    video = page.locator("video:visible").first
    video.wait_for()
    video.evaluate("""v => {
        v.muted=true;
        if(v.textTracks.length) v.textTracks[0].mode='showing';
        return v.play();
    }""")
    page.wait_for_function("""() => [...document.querySelectorAll('video')].some(v =>
      v.offsetWidth && v.currentTime>0.25 && v.textTracks.length && v.textTracks[0].cues?.length)""")
    video.evaluate("v => {v.pause(); v.currentTime=v.duration/2}")
    page.wait_for_function("""() => [...document.querySelectorAll('video')].some(v =>
      v.offsetWidth && v.paused && !v.seeking && Math.abs(v.currentTime-v.duration/2)<0.2)""")
    return dict(url=url, revision=revision, chapter=chapter, checked=datetime.now(UTC).isoformat())


def command(args):
    if args.action == "snapshot":
        return snapshot(args.source, args.target, args.expected)
    from playwright.sync_api import sync_playwright

    from course_kit.publication import _git

    root = project_root()
    revision = _git(root, "rev-parse", "HEAD")
    if not re.fullmatch("[0-9a-f]{40,64}", revision) or _git(root, "status", "--porcelain"):
        raise ValueError("Select the clean expected course revision")
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        report = smoke(browser.new_page(), args.url, revision, args.chapter)
        browser.close()
    with args.target.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    return 0


def add_parsers(sub):
    actions = sub.add_parser("recovery", help="Check a guest deployment or copy SQLite").add_subparsers(
        dest="action", required=True
    )
    p = actions.add_parser("snapshot")
    p.add_argument("source", type=Path)
    p.add_argument("target", type=Path)
    p.add_argument("--expected", help="Verify backup SHA256 before restoring to a new path")
    p.set_defaults(func=command)
    p = actions.add_parser("smoke")
    p.add_argument("url", type=app_url)
    p.add_argument("chapter", help="Complete first-part chapter navigation label")
    p.add_argument("target", type=Path)
    p.set_defaults(func=command)
