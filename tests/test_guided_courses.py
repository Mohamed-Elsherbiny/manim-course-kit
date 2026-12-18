"""Regression tests for the account-free path and publication boundaries."""

import json
from pathlib import Path
from zipfile import ZipFile

import pytest
from streamlit.testing.v1 import AppTest

from course_kit import art_library, lesson_builder, static_site
from course_kit.registry import load_part
from course_kit.studio.launch import EDIT_ENV
from course_kit.studio.start import EXAMPLE
from course_kit.validate import validate_course


def lesson():
    return dict(
        EXAMPLE, alternative="12 m", cues=[dict(text="The sensor reads fourteen metres.", pause=1, illustrate=True)]
    )


def test_reviewed_lesson(tmp_path):
    draft = lesson()
    draft["title"] = "<script>alert(1)</script>"
    draft["feedback"] = "INSTRUCTOR ONLY"
    root = lesson_builder.create(draft, tmp_path)
    assert not validate_course(root)
    assert (root / "animations/part01.py").read_text() == lesson_builder.SCENE
    (root / "secret").write_text("PRIVATE")
    with pytest.raises(ValueError, match="needs video"):
        static_site.export(root, tmp_path / "bad.zip")
    out = tmp_path / "site.zip"
    static_site.export(root, out, media="text")
    with ZipFile(out) as archive:
        assert archive.namelist() == ["index.html"]
        html = archive.read("index.html").decode()
        assert "INSTRUCTOR ONLY" not in html and "PRIVATE" not in html
        assert "<script>" not in html and "&lt;script&gt;" in html and "<fieldset>" in html
    with pytest.raises(FileExistsError):
        static_site.export(root, out, media="text")


def test_library_isolation(tmp_path):
    data = b'<svg xmlns="http://www.w3.org/2000/svg" width="50" height="20"><circle cx="10" cy="5" r="2"/></svg>'
    library = tmp_path / "library"
    art = art_library.add(library, "Sensor", "Author", "Reuse allowed", "svg", data)
    assert list(art_library.search(library, "sensor"))[0][0] == art
    first, second = [lesson_builder.create(lesson(), tmp_path, art) for _ in range(2)]

    def image(p):
        return next((p / "assets/visuals/local").glob("*.svg"))

    image(first).write_bytes(b"edited")
    assert image(second).read_bytes() == data
    (art / "art.svg").write_bytes(data.replace(b'cx="10"', b'cx="11"'))
    with pytest.raises(ValueError, match="changed"):
        lesson_builder.create(lesson(), tmp_path, art)
    assert not validate_course(second)


def test_invalid_input_and_network_boundary(tmp_path, monkeypatch):
    draft = lesson()
    draft["cues"][0]["pause"] = float("nan")
    with pytest.raises(ValueError):
        lesson_builder.create(draft, tmp_path)
    assert not list(tmp_path.iterdir())
    for url in ["http://example.org", "https://example.org", "http://127.0.0.1@outside.invalid"]:
        with pytest.raises(ValueError):
            lesson_builder.suggest("Test", "example", url)
    monkeypatch.setenv("COURSE_KIT_AUTHOR_KEY", "not-a-real-key")
    monkeypatch.delenv("COURSE_KIT_AUTHOR_ENDPOINT", raising=False)
    with pytest.raises(ValueError, match="AUTHOR_ENDPOINT"):
        lesson_builder.suggest("Notes", "model", "https://unexpected.invalid", remote=True)


def test_editor(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv(EDIT_ENV, "1")
    at = AppTest.from_string("from course_kit.studio.start import home\nhome()", default_timeout=30).run()

    def click(label):
        next(b for b in at.button if b.label == label).click().run()
        assert not at.exception and not at.error

    click("Try a sensor estimation example")
    at.radio[0].set_value("Guided course").run()
    click("Use one scene per line")
    click("Add scene")
    click("Undo")
    assert not (tmp_path / "Course Kit").exists()
    at.text_input(key="guide_alternative").input("12 m").run()
    click("Approve and save course")
    root = Path(at.session_state["studio_created_course"])
    assert len(load_part("part01", root).chapter("S01").narration) == 2


def test_local_request(monkeypatch):
    calls = []

    class Server:
        def __init__(self, *args, **kw):
            pass

        def request(self, method, path, body, headers):
            calls.append((json.loads(body), headers))

        def getresponse(self):
            return self

        status = 200

        def read(self, limit):
            return b'{"choices":[{"message":{"content":"One.\\nTwo."}}]}'

        def close(self):
            pass

    monkeypatch.setenv("COURSE_KIT_AUTHOR_KEY", "private")
    monkeypatch.setattr(lesson_builder, "HTTPConnection", Server)
    assert lesson_builder.suggest("approved", "test") == ["One.", "Two."]
    assert len(calls) == 1 and "Authorization" not in calls[0][1]


def test_revision_undo_and_recovery(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv(EDIT_ENV, "1")
    monkeypatch.setattr(lesson_builder, "suggest", lambda *a, **kw: ["A proposed revision."])
    at = AppTest.from_string("from course_kit.studio.start import home\nhome()", default_timeout=30).run()

    def click(label):
        next(b for b in at.button if b.label == label).click().run()
        assert not at.exception and not at.error

    click("Try a worked physics example")
    at.radio[0].set_value("Guided course").run()
    click("Use one scene per line")
    at.selectbox[0].select("Ollama").run()
    before = at.session_state.timeline
    click("Request a proposed outline")
    assert at.session_state.timeline == before
    click("Use proposed scenes")
    assert at.session_state.timeline[0]["text"] == "A proposed revision."
    click("Undo")
    assert at.session_state.timeline == before
    saved = lesson()
    restored = AppTest.from_string("from course_kit.studio.start import home\nhome()", default_timeout=30).run()
    restored.radio[0].set_value("Guided course").run()
    if hasattr(restored.get("file_uploader")[0], "upload"):
        restored.get("file_uploader")[0].upload("lesson.json", json.dumps(saved).encode(), "application/json").run()
        at = restored
        click("Restore script and replace this draft")
        assert at.session_state.timeline[0]["text"] == saved["cues"][0]["text"]


def test_downloaded_models_are_local(monkeypatch):
    class Ollama:
        status = 200

        def __init__(self, host, port, timeout):
            assert host == "127.0.0.1" and port == 11434 and timeout <= 5

        def request(self, method, path):
            assert (method, path) == ("GET", "/api/tags")

        def getresponse(self):
            return self

        def read(self, limit):
            return b'{"models":[{"name":"demo","size":1200}]}'

        def close(self):
            pass

    monkeypatch.setattr(lesson_builder, "HTTPConnection", Ollama)
    assert lesson_builder.local_models() == {"demo": 1200}
