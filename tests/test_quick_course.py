"""Quick course onboarding and data boundaries. No network or speech packages required."""

import json
from pathlib import Path
from zipfile import ZipFile

import pytest
from streamlit.testing.v1 import AppTest

from course_kit import lesson_builder, quick_course
from course_kit.narration.tts import TTSSettings
from course_kit.studio.launch import EDIT_ENV
from course_kit.studio.start import EXAMPLE


def reviewed():
    return dict(EXAMPLE, alternative="14 m", cues=[{"text": "The estimate is eleven metres.", "pause": 0.5}])


def test_quick_draft(monkeypatch):
    def respond(prompt, model, *, schema):
        assert model == "test" and "teacher notes" in prompt
        assert schema["additionalProperties"] is False
        return json.dumps(dict(reviewed(), scenes=["One.", "Two.", "Three."], code="untrusted"))

    monkeypatch.setattr(lesson_builder, "request_text", respond)
    draft = quick_course.outline("teacher notes", "test")
    assert set(draft) == set(lesson_builder.FIELDS) | {"cues"}
    assert len(draft["cues"]) == 3
    with pytest.raises(ValueError, match="downloaded"):
        quick_course.outline("teacher notes", "model:cloud")
    monkeypatch.setattr(lesson_builder, "request_text", lambda *a, **kw: "{}")
    with pytest.raises(ValueError, match="incomplete"):
        quick_course.outline("teacher notes", "test")


def test_preview_isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(quick_course, "runtime", lambda: None)
    monkeypatch.setattr(quick_course, "install", lambda: pytest.fail("unexpected installation"))
    with pytest.raises(ValueError, match="download"):
        quick_course.preview(reviewed(), "Heart")
    monkeypatch.setattr(quick_course, "runtime", lambda: True)
    monkeypatch.setattr(quick_course.kokoro_engine, "verify_assets", lambda *a: ["missing"])
    runs = []

    def command(root, action, *args, online=False):
        runs.append((root, action, online))
        assert TTSSettings.load(root).voice == "am_michael"
        if action == "Voice preview":
            out = root / "build/narration_preview"
            out.mkdir(parents=True)
            (out / "preview.wav").write_bytes(b"sample")

    monkeypatch.setattr(quick_course, "command", command)
    with pytest.raises(ValueError, match="download"):
        quick_course.preview(reviewed(), "Michael")
    assert not runs
    assert quick_course.preview(reviewed(), "Michael", allow_setup=True) == b"sample"
    assert [(a, b) for _, a, b in runs] == [("Voice setup", True), ("Voice preview", False)]
    assert not runs[0][0].exists()


def test_failed_build_keeps_project(tmp_path, monkeypatch):
    seen = []

    def command(root, action, *args):
        seen.append((root, action))
        if action == "Video rendering":
            raise RuntimeError("no renderer")

    monkeypatch.setattr(quick_course, "command", command)
    with pytest.raises(RuntimeError, match="no renderer"):
        quick_course.generate(reviewed(), "Bella", tmp_path, lambda *_: None)
    root = seen[0][0]
    assert [a for _, a in seen] == ["Narration", "Video rendering"]
    assert TTSSettings.load(root).voice == "af_bella"
    assert (root / "content/course.json").exists() and not (root / "site.zip").exists()


def test_quick_interface(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv(EDIT_ENV, "1")
    monkeypatch.setattr(lesson_builder, "local_models", lambda: {})
    monkeypatch.setattr(quick_course, "preview", lambda *a, **kw: b"RIFFtest")
    at = AppTest.from_string("from course_kit.studio.start import home\nhome()", default_timeout=12).run()

    def click(label):
        next(b for b in at.button if b.label == label).click().run()
        assert not at.exception and not at.error

    assert at.radio[0].value == "Quick course"
    click("Try a sensor estimation example")
    assert at.selectbox(key="quick_voice").value == "Heart"
    click("Preview narration")
    assert any(b.label == "Generate course" for b in at.button)
    at.selectbox(key="quick_voice").select("Michael").run()
    assert not any(b.label == "Generate course" for b in at.button)
    click("Preview narration")
    next(f for f in at.text_area if f.label.startswith("Narration")).input("A new line.").run()
    assert not any(b.label == "Generate course" for b in at.button)
    at.toggle(key="quick_video").set_value(False).run()
    click("Generate course")
    root = Path(at.session_state["quick_saved"])
    with ZipFile(root / "site.zip") as z:
        assert z.namelist() == ["index.html"] and b"A new line." in z.read("index.html")
    click("Return to draft")
    assert next(f for f in at.text_area if f.label.startswith("Narration")).value == "A new line."
