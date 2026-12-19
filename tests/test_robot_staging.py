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
    at.text_area[-1].input("11 m")
    next(b for b in at.button if b.label == "Preview reflection").click().run()
    next(b for b in at.button if b.label == "Confirm submission").click().run()
    assert not at.exception and any("Submission saved" in i.value for i in at.success)


def test_private_roles(monkeypatch):
    from types import SimpleNamespace

    import requests

    role = "learner"
    work = []
    feedback = []

    def request(method, url, headers, json, **kwargs):
        assert headers["apikey"].startswith("sb_publishable_")
        if "token?" in url:
            result = {"access_token": "test"}
        else:
            assert headers["Authorization"] == "Bearer test"
            if url.endswith("/user"):
                result = {"email_confirmed_at": "yes", "id": "12345678-1234-1234-1234-123456789012"}
            elif "robot_members" in url:
                result = [{"kind": role}]
            elif "kit_progress" in url:
                result = []
            else:
                result = feedback if "kit_feedback" in url else work
                if method == "POST":
                    result.append(dict(json, created="today"))
        return SimpleNamespace(status_code=200, content=True, json=lambda: result)

    monkeypatch.setattr(requests, "request", request)
    app = AppTest.from_file(str(APP), default_timeout=20).run()
    next(t for t in app.toggle if t.label == "Private classroom sign-in").set_value(True).run()

    def click(name):
        next(b for b in app.button if b.label == name).click().run()
        assert not app.exception

    click("Sign in")
    next(a for a in app.text_area if a.label.startswith("What is")).input("11 m")
    click("Submit written answer")
    assert work[0]["answer"] == "11 m"
    role = "teacher"
    app.run()
    next(a for a in app.text_input if a.label == "Feedback").input("Good")
    click("Return feedback")
    assert feedback[0]["work_id"] == work[0]["work_id"]
    click("Sign out")
    assert "robot_access" not in app.session_state
