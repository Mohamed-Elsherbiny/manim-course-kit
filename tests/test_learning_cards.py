"""Rebuild both teaching examples without AI, speech synthesis or rendering."""

import json
from pathlib import Path
from zipfile import ZipFile

from course_kit import lesson_builder, static_site

CARDS = Path(__file__).resolve().parents[1] / "examples/learning_cards"


def test_rebuild_learning_cards(tmp_path):
    tasks = json.loads((CARDS / "tasks.json").read_text(encoding="utf-8"))
    assert {t["lesson"] for t in tasks} == {"gain.json", "variance.json"}
    for task in tasks:
        assert all(task[k] for k in ("using", "explaining", "misconception", "practice", "source", "review"))
        draft = json.loads((CARDS / task["lesson"]).read_text(encoding="utf-8"))
        course = lesson_builder.create(draft, tmp_path)
        [(chapter, _)] = static_site.chapters(course)
        assert chapter.objective == draft["goal"]
        q = chapter.reflection
        assert q["options"][q["correct"]] == draft["answer"]
        assert [cue.text for cue in chapter.narration] == [cue["text"] for cue in draft["cues"]]
        archive = tmp_path / (task["lesson"] + ".zip")
        static_site.export(course, archive, media="text")
        with ZipFile(archive) as site:
            html = site.read("index.html").decode()
        assert html.index("predict-1") < html.index(draft["cues"][0]["text"]) < html.index("reflect-1")
