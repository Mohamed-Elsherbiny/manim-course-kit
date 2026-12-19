import runpy
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from course_kit.classroom.service import Classroom, Database, Identity
from course_kit.static_site import chapters

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/compare_migration.py"
compare = runpy.run_path(str(SCRIPT))["compare"]


class MigrationComparison(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.old = Path(temp.name) / "before"
        self.new = Path(temp.name) / "after"
        course = self.old / "course"
        shutil.copytree(ROOT / "tests/fixture_course/content", course / "content")
        for ch, _ in chapters(course):
            for path in (ch.video_path, ch.caption_path, ch.timing_path):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"fixture")
        db = Database(self.old / "classroom.sqlite")
        db.migrate()
        teacher = Identity("demo", "teacher")
        learner = Identity("demo", "student")
        room = Classroom(db, "demo", frozenset([teacher]))
        room.submit(learner, "work1", "D01", "v1", "private response")
        room.add_feedback(teacher, learner, "work1", "pass", "private comment")
        room.save_progress(learner, "D01", True)
        (self.old / "gradebook.csv").write_text(room.gradebook(teacher), encoding="utf-8")
        shutil.copytree(self.old, self.new)

    def test_equal_and_wrong_chapter_count(self):
        assert compare(self.old, self.new, 2) == []
        self.assertRaises(ValueError, compare, self.old, self.new, 6)

    def test_changes_and_redaction(self):
        with Database(self.new / "classroom.sqlite").transaction() as db:
            db.execute("UPDATE kit_work SET answer='another response'")
            db.execute("DELETE FROM kit_feedback")
            db.execute("DELETE FROM kit_progress")
        ch, _ = next(chapters(self.new / "course"))
        ch.video_path.write_bytes(b"different")
        result = subprocess.run([sys.executable, SCRIPT, self.old, self.new], capture_output=True, text=True)
        assert result.returncode == 1
        assert result.stdout.strip() == "Differences in media, kit_work, kit_feedback, kit_progress"
        assert not result.stderr

    def test_duplicate_and_edited_export(self):
        path = self.new / "gradebook.csv"
        content = path.read_text(encoding="utf-8")
        path.write_text(content.replace("private comment", "different"), encoding="utf-8")
        assert compare(self.old, self.new) == ["gradebook"]
        path.write_text(content + content.splitlines()[-1], encoding="utf-8")
        self.assertRaises(ValueError, compare, self.old, self.new)

    def test_no_creation_if_database_missing(self):
        db = self.new / "classroom.sqlite"
        db.unlink()
        self.assertRaises(sqlite3.OperationalError, compare, self.old, self.new)
        assert not db.exists()
