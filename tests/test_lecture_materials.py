from types import SimpleNamespace

import pytest
from streamlit.testing.v1 import AppTest

from course_kit.studio import materials as m
from course_kit.studio.launch import EDIT_ENV


def test_limits():
    def item(size):
        return SimpleNamespace(name="lecture.pdf", size=size)

    full = [item(500 * m.MIB)] * 10 + [item(120 * m.MIB)]
    m.validate(full, 500, 5120)
    for files in (full + [item(1)], [item(500 * m.MIB + 1)], [item(0)]):
        with pytest.raises(ValueError):
            m.validate(files, 500, 5120)
    m.validate([item(501 * m.MIB)], 600, 1024)


def test_folder(tmp_path, monkeypatch):
    folder = tmp_path / "week"
    folder.mkdir()
    cache = tmp_path / ".index"
    cache.mkdir()
    doc = folder / "slides.TXT"
    doc.write_text("position observer")
    (folder / "other.md").write_text("dynamics")
    (folder / "video.mp4").write_bytes(b"video")
    (folder / "link.txt").symlink_to(doc)
    files = m.scan(tmp_path)
    assert len(files) == 2
    calls = []
    original = m.extract

    def track(path, out):
        calls.append(path)
        original(path, out)

    monkeypatch.setattr(m, "extract", track)
    text, skipped = m.passages(files, tmp_path, cache, "observer")
    assert not skipped and text.startswith("[week/slides.TXT")
    expected = m.fingerprint(doc)
    target = tmp_path / "stage"
    m.stage(doc, target, expected)
    assert target.read_bytes() == doc.read_bytes()
    target.unlink()
    doc.write_text("velocity observer")
    text, _ = m.passages(files, tmp_path, cache, "observer")
    assert len(calls) == 3 and "velocity" in text and "position" not in text
    with pytest.raises(OSError):
        m.stage(doc, target, expected)
    assert not target.exists()


def test_folder_review(tmp_path, monkeypatch):
    monkeypatch.setenv(EDIT_ENV, "1")
    (tmp_path / "week.md").write_text("sensor calibration")
    at = AppTest.from_string("from course_kit.studio.start import home\nhome()", default_timeout=15).run()
    at.radio[0].set_value("Course with Copilot").run()
    at.button[0].click().run()
    at.radio[1].set_value("Local folder").run()
    next(f for f in at.text_input if f.label == "Local folder path").input(str(tmp_path)).run()
    assert not at.exception and any("sensor calibration" in f.value for f in at.text)
