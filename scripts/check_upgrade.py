"""Rehearse upgrading a customized 0.3 project using the real Copier template history."""

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from copier import run_copy, run_update

from course_kit.registry import load_part


def check():
    source = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "course"
        run_copy(str(source), root, vcs_ref="v0.3.0", defaults=True, quiet=True)

        def git(*args):
            subprocess.run(["git", *args], cwd=root, capture_output=True, check=True)

        git("init")
        lesson = root / "content/part01/lesson.json"
        original = lesson.read_bytes()
        custom = root / "instructor.md"
        custom.write_text("Keep instructor notes", encoding="utf-8")
        readme = root / "README.md"
        before = readme.read_text(encoding="utf-8")
        assert "course-kit deploy guide" not in before
        readme.write_text("Local introduction\n" + before, encoding="utf-8")
        git("add", ".")
        git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-m", "fixture")
        run_update(root, vcs_ref="HEAD", defaults=True, overwrite=True, quiet=True)
        updated = readme.read_text(encoding="utf-8")
        assert updated.startswith("Local introduction") and "course-kit deploy guide" in updated
        assert "<<<<<<<" not in updated and not list(root.rglob("*.rej"))
        assert custom.read_text(encoding="utf-8") == "Keep instructor notes"
        assert lesson.read_bytes() == original and load_part("part01", root).chapter("S01")
        if "--render" in sys.argv:
            from course_kit.authoring.artifacts import captions_match, read_timing, timing_mismatches
            from course_kit.quality import audit
            from course_kit.registry import course_context

            env = dict(os.environ, COURSE_ROOT=str(root), PYTHONPATH=str(root / "src"))
            start = time.monotonic()
            subprocess.run(
                [sys.executable, "-m", "course_kit.cli", "render", "--part", "part01", "--chapter", "S01"],
                env=env,
                cwd=root,
                check=True,
                timeout=180,
            )
            with course_context(root):
                ch = load_part("part01", root).chapter("S01")
                timing = read_timing(ch.timing_path)
                assert captions_match(ch, timing) and not timing_mismatches(ch, timing)
                assert timing["experiments"]
                result = audit(root, ch)
                assert len(result["frames"]) == 3 * len(ch.narration)
                elapsed = time.monotonic() - start
                for item in result["findings"]:
                    print("Reference review", item)
                print(
                    "Reference render",
                    round(elapsed, 2),
                    "seconds",
                    len(result["frames"]),
                    "frames",
                    len(result["findings"]),
                    "review flags",
                )
                assert elapsed <= 60, "Draft render exceeded the one-minute CI budget"
        print("Copier upgrade preserved customized README, instructor notes and lesson")


if __name__ == "__main__":
    check()
