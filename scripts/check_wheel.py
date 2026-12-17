"""Run from a clean wheel installation. Uses only a temporary course and synthetic learner."""

import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

os.environ["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"


def check():
    from streamlit.testing.v1 import AppTest

    import course_kit
    from course_kit.classroom.service import Classroom, Database, Identity
    from course_kit.cli import build_parser
    from course_kit.distribution import digest
    from course_kit.migrate import migrate
    from course_kit.recovery import snapshot

    installed = Path(course_kit.__file__).resolve().parent
    assert installed.is_relative_to(Path(sys.prefix).resolve()), "Use the installed wheel"
    for path in ["_template/copier.yml", "ui/prediction.html", "ui/slide_player.html"]:
        assert (installed / path).is_file()
    base = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)
        root = shutil.copytree(base / "tests/fixture_course", folder / "course")
        os.environ["COURSE_ROOT"] = str(root)
        original = (root / "content/course.json").read_bytes()
        backup = folder / "manifest.json"
        migrate(root, backup, approve=migrate(root))
        parser = build_parser()
        assert parser.parse_args(["deploy", "guide"]).action == "guide"
        app = AppTest.from_file(str(root / "app.py")).run(timeout=20)
        assert not app.exception and app.radio
        app.radio[1].set_value("D01").run(timeout=20)
        assert not app.exception
        migrate(root, backup, True, migrate(root, backup, True))
        assert (root / "content/course.json").read_bytes() == original
        path = folder / "classroom.db"
        db = Database(path)
        db.migrate()
        user = Identity("test", "one")
        Classroom(db, "demo").save_progress(user, "D01", True)
        copy = folder / "backup.db"
        restored = folder / "rehearsal.db"
        snapshot(path, copy)
        snapshot(copy, restored, digest(copy))
        assert Classroom(Database(restored), "demo").progress(user)["D01"]
        assert not Classroom(Database(restored), "other").progress(user)
    print("Wheel checks passed", course_kit.__version__, installed)


if __name__ == "__main__":
    start = time.monotonic()
    check()
    print(f"Elapsed {time.monotonic() - start:.2f} seconds")
