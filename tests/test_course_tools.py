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
                assert "Choose your next step" in html
                assert "Fixture note" not in html
            ch, _ = next(static_site.chapters(root))
            ch.video_path.parent.mkdir(parents=True)
            ch.video_path.write_bytes(b"demo")
            plan = static_site.delivery_plan(root)
            assert plan["media_bytes"] == 4
            assert plan["chapters"][0]["missing_or_empty"] == [".vtt", ".json"]
            assert plan["chapters"][0]["objects"] == ["demo-D01.mp4", "demo-D01.vtt"]
            assert str(root) not in json.dumps(plan)

    def test_feedback(self):
        from course_kit import practice

        card = {"using": "Calculate", "explaining": "Why?", "practice": "Replay"}
        assert practice.guidance(card)[1] == "Calculate"
        assert practice.guidance(card, "retry")[1] == "Replay"
        assert practice.guidance(card, "explain")[1] == "Why?"
        assert practice.guidance(card, "ready")[1] != "Calculate"
        assert "Too few" in practice.discussion(card, ["retry"] * 4)["prompt"]
        report = practice.discussion(card, ["retry", "retry", "retry", "ready", "explain", None])
        assert report == {"total": 6, "answered": 5, "missing": 1, "prompt": "Replay"}
        assert practice.discussion(card, ["explain"] * 5)["prompt"] == "Why?"
        self.assertRaises(ValueError, practice.discussion, card, ["unknown"])

    def test_large_plan_without_reading_video(self):
        from types import SimpleNamespace

        media = SimpleNamespace(is_file=lambda: True, stat=lambda: SimpleNamespace(st_size=1024**3))
        chapter = SimpleNamespace(video_path=media, timing_path=media, caption_path=media, part_id="part")
        rows = [(SimpleNamespace(**vars(chapter), id=str(i)), []) for i in range(3)]
        with patch.object(static_site, "chapters", return_value=rows):
            assert static_site.delivery_plan(None)["media_bytes"] == 6 * 1024**3
            rows.append(rows[0])
            self.assertRaises(ValueError, static_site.delivery_plan, None)

    def test_recorded_review(self):
        from types import SimpleNamespace

        from course_kit.studio import guided

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / "lesson.mp4"
            captions = root / "lesson.vtt"
            timing = root / "timing.json"
            timing.write_text('{"cues":[{"start":2.4,"end":5.2,"text":"Check"}]}', encoding="utf-8")
            video.write_bytes(b"fixture")
            captions.write_text("WEBVTT", encoding="utf-8")
            ch = SimpleNamespace(video_path=video, caption_path=captions, timing_path=timing)
            with (
                patch.object(guided, "st") as ui,
                patch("course_kit.authoring.artifacts.timing_mismatches", return_value=[]) as mismatch,
                patch("course_kit.authoring.artifacts.captions_match", return_value=True),
            ):
                ui.selectbox.return_value = 0
                guided.review_playback([(ch, [])])
                ui.video.assert_called_once_with(str(video), start_time=2, subtitles=str(captions))
                mismatch.return_value = ["changed"]
                guided.review_playback([(ch, [])])
                ui.warning.assert_called_once()
                ui.video.assert_called_once()
