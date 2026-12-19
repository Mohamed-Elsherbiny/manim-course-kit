from pathlib import Path

from streamlit.testing.v1 import AppTest

from course_kit.classroom.service import Database, Identity
from course_kit.ui import catalog

APP = Path(__file__).resolve().parents[1] / "examples/classroom/streamlit_app.py"


def test_preview_robot():
    at = AppTest.from_file(str(APP), default_timeout=20).run()
    assert not at.exception
    assert any("Guest preview" in i.value for i in at.info)
    at.button[0].click().run()
    assert not at.exception and not any("Confirm submission" in b.label for b in at.button)


def test_enrollment_robot(tmp_path, monkeypatch):
    db = Database(tmp_path / "test.sqlite")
    db.migrate()
    config = {
        "database_url": str(db.location),
        "courses": {"robot_staging": {"students": [{"issuer": "demo", "subject": "one", "cohort": "demo"}]}},
    }
    monkeypatch.setattr(catalog, "classroom_session", lambda: (config, None, Identity("demo", "two")))
    at = AppTest.from_file(str(APP), default_timeout=20)
    at.secrets["classroom"] = config
    at.run()
    assert not at.exception and not any(b.label == "Open course" for b in at.button)
    monkeypatch.setattr(catalog, "classroom_session", lambda: (config, None, Identity("demo", "one")))
    at.run()
    next(b for b in at.button if b.label == "Open course").click().run()
    assert not at.exception
    next(b for b in at.button if b.label == "Start with chapter 1").click().run()
    at.text_area[-1].input("11 m").run()
    next(b for b in at.button if b.label == "Preview reflection").click().run()
    next(b for b in at.button if b.label == "Confirm submission").click().run()
    assert not at.exception and any("Submission saved" in i.value for i in at.success)
