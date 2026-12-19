import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/check_offline_voice.py"


class VoiceAudit(TestCase):
    def run_preview(self, code, expected):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "content").mkdir()
            (root / "content/course.json").write_text("{}", encoding="utf-8")
            package = root / "course_kit"
            package.mkdir()
            (package / "__init__.py").touch()
            (package / "cli.py").write_text(
                "def main(args):\n    assert args == ['narrate', 'preview']\n    print('private')\n    " + code,
                encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, SCRIPT, root],
                capture_output=True,
                text=True,
                timeout=30,
                env=dict(os.environ, PYTHONPATH=folder),
            )
            assert result.returncode == expected, result.stdout
            assert "private" not in result.stdout + result.stderr
            return result.stdout

    def test_completed_and_failed_previews(self):
        self.run_preview("return 0", 0)
        self.run_preview("raise ValueError('private')", 2)

    def test_caught_attempt_detected(self):
        output = self.run_preview(
            """import socket
    try:
        socket.getaddrinfo('private.invalid', 443)
    except OSError:
        pass
    return 0""",
            1,
        )
        assert "socket.getaddrinfo" in output

    def test_direct_connection(self):
        output = self.run_preview(
            """import socket
    with socket.socket() as sock:
        sock.connect(('127.0.0.1', 1))""",
            1,
        )
        assert "socket.connect" in output
