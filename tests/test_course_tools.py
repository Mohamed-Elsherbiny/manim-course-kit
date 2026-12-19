import argparse
import json
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from course_kit import lesson_builder, static_site


class TestCourseTools(TestCase):
    def test_connections(self):
        with (
            patch.object(lesson_builder, "HTTPConnection") as local,
            patch.object(lesson_builder, "HTTPSConnection") as web,
        ):
            with patch.dict(os.environ, COURSE_KIT_CHAT_MODE="manual"):
                self.assertRaises(ValueError, lesson_builder.probe_chat, "test")
                self.assertRaises(ValueError, lesson_builder.local_models)
            with patch.dict(os.environ, COURSE_KIT_CHAT_MODE="local"):
                self.assertRaises(ValueError, lesson_builder.probe_chat, "test", "https://example.org", remote=True)
            local.assert_not_called()
            web.assert_not_called()

    def test_probe(self):
        parser = argparse.ArgumentParser()
        lesson_builder.add_parsers(parser.add_subparsers())
        args = parser.parse_args(["lesson", "probe", "--model", "tiny"])
        with patch.object(lesson_builder, "request_text", return_value="READY") as request:
            assert args.func(args) == 0
            prompt = "Reply with only the word READY."
            request.assert_called_once_with(prompt, "tiny", lesson_builder.OLLAMA, remote=False)
            request.return_value = "irrelevant"
            self.assertRaises(ValueError, lesson_builder.probe_chat, "tiny")

    def test_plan_and_cards(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(Path(__file__).parent / "fixture_course/content", root / "content")
            path = root / "content/demo/lesson.json"
            lesson = json.loads(path.read_text(encoding="utf-8"))
            lesson["chapters"][1]["prerequisites"] = ["D01"]
            path.write_text(json.dumps(lesson), encoding="utf-8")
            cards = static_site.practice_cards(root)
            assert cards[1]["prerequisites"] == ["D01"]
            assert cards[0]["using"] == "Press the button."
            assert "teacher_notes" not in json.dumps(cards)
            assert "correct" not in json.dumps(cards)
            out = root / "text.zip"
            static_site.export(root, out, media="text")
            with ZipFile(out) as site:
                html = site.read("index.html").decode()
                assert 'Review first · <a href="#lesson-1">First Chapter</a>' in html
            ch, _ = next(static_site.chapters(root))
            ch.video_path.parent.mkdir(parents=True)
            ch.video_path.write_bytes(b"demo")
            plan = static_site.delivery_plan(root)
            assert plan["media_bytes"] == 4
            assert plan["chapters"][0]["missing_or_empty"] == [".vtt", ".json"]
            assert plan["chapters"][0]["objects"] == ["demo-D01.mp4", "demo-D01.vtt"]
            assert str(root) not in json.dumps(plan)
