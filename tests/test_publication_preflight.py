import runpy
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import TestCase

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/check_publication.py"
TOOLS = runpy.run_path(str(SCRIPT))
inspect_plan = TOOLS["inspect"]


class PublicationPreflight(TestCase):
    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.course, text=True, stderr=subprocess.PIPE).strip()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.course = Path(temp.name) / "private-course"
        self.course.mkdir()
        self.git("init", "-b", "main")
        self.git("config", "user.email", "test@example.org")
        self.git("config", "user.name", "Test")
        for name in TOOLS["REQUIRED"]:
            path = self.course / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b"fixture")
        self.git("add", ".")
        self.git("commit", "-m", "baseline")
        self.old = self.git("rev-parse", "HEAD")
        self.git("init", "--bare", "../remote.git")
        self.git("remote", "add", "origin", "../remote.git")
        self.git("push", "-u", "origin", "main")
        self.git("commit", "--allow-empty", "-m", "candidate")

    def test_local_only(self):
        before = self.git("show-ref")
        (self.course.parent / "remote.git").rename(self.course.parent / "unavailable.git")
        report = inspect_plan(self.course, "main", self.old)
        assert report["cached_upstream"] == self.old
        assert report["commits_ahead"] == 1
        assert report["remote_contacted"] is False
        assert self.git("show-ref") == before

    def test_wrong_branch_or_unpublished_rollback(self):
        self.assertRaises(ValueError, inspect_plan, self.course, "develop", self.old)
        self.assertRaises(ValueError, inspect_plan, self.course, "main", self.git("rev-parse", "HEAD"))

    def test_missing_input_or_different_destination(self):
        self.git("remote", "set-url", "--push", "origin", "../other.git")
        self.assertRaises(ValueError, inspect_plan, self.course, "main", self.old)
        self.git("config", "--unset", "remote.origin.pushurl")
        self.git("rm", "cloud/requirements.txt")
        self.git("commit", "-m", "missing input")
        self.assertRaises(ValueError, inspect_plan, self.course, "main", self.old)

    def test_untracked_redaction_and_staged_changes(self):
        (self.course / "private-name.txt").write_bytes(b"private-answer")
        result = subprocess.run(
            [sys.executable, SCRIPT, self.course, "--branch", "main", "--rollback", self.old],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 1
        assert "private" not in result.stdout + result.stderr
        self.git("add", ".")
        self.assertRaises(ValueError, inspect_plan, self.course, "main", self.old)
