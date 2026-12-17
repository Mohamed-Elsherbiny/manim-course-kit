import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from course_kit.classroom.email_codes import EmailCodes, LoginError
from course_kit.registry import load_course

PROJECT = "a" * 20
KEY = "sb_publishable_fake"
ISSUER = f"https://{PROJECT}.supabase.co/auth/v1"


def test_email_provider_rejects_bad_settings():
    with pytest.raises(ValueError):
        EmailCodes("invalid.example.org", KEY)
    with pytest.raises(ValueError):
        EmailCodes(PROJECT, "sb_secret_private")
    assert KEY not in repr(EmailCodes(PROJECT, KEY))


def test_email_signin(course_root, monkeypatch):
    course = load_course(course_root).course_id
    config = {
        "email_codes": {"project": PROJECT, "publishable_key": KEY},
        "database_url": "unused",
        "reviewers": {course: [{"issuer": ISSUER, "subject": "teacher"}]},
    }
    monkeypatch.setattr(st, "secrets", {"classroom": config})
    log = []
    user = {"email": "test@example.org", "email_confirmed_at": "today", "id": "learner"}

    def request(self, route, payload=None, token=None):
        log.append(route)
        if route == "otp":
            assert payload == {"email": "test@example.org", "create_user": False}
            return {}
        if route == "verify":
            if payload["token"] != "123456":
                raise LoginError
            return {"access_token": "temporary"}
        assert token == "temporary"
        if route == "user":
            return user
        assert route == "logout?scope=local"
        return {}

    monkeypatch.setattr(EmailCodes, "request", request)
    script = """
from course_kit.classroom.ui import classroom_hooks
from course_kit.registry import load_course
course = load_course()
hooks = classroom_hooks(course)
hooks.account_page(course)
"""

    def login():
        app = AppTest.from_string(script).run()
        app.text_input[0].set_value("test@example.org")
        app.button[0].click().run()
        app.text_input[0].set_value("000000")
        app.button[0].click().run()
        assert app.error
        app.text_input[0].set_value("123456")
        app.button[0].click().run()
        assert not app.exception
        return app

    app = login()
    assert app.caption[0].value == "Signed in as learner"
    assert not any(c.label == "Instructor review" for c in app.checkbox)
    app.button[0].click().run()
    assert log[-1] == "logout?scope=local" and "_email_session" not in app.session_state
    user["id"] = "teacher"
    teacher = login()
    assert any(c.label == "Instructor review" for c in teacher.checkbox)
    user.clear()
    teacher.run()
    assert "_email_session" not in teacher.session_state and teacher.warning


def test_email_guide(course_root, tmp_path, monkeypatch, capsys):
    import tomllib

    from course_kit.classroom.setup import settings
    from course_kit.cli import main

    (course_root / "streamlit_app.py").write_text("classroom_hooks")
    url = "https://demo.streamlit.app"
    assert main(["deploy", "guide", "--classroom", url, "--email-codes"]) == 1  # no lock or media
    out = capsys.readouterr().out
    config = out[out.index("[classroom]") : out.index("Apply the classroom")]
    assert "auth" not in tomllib.loads(config)
    private = course_root / ".streamlit/secrets.toml"
    private.parent.mkdir(exist_ok=True)
    private.write_text(
        config.replace("PROJECT_REF", PROJECT)
        .replace("REPLACE_WITH_PUBLISHABLE_KEY", KEY)
        .replace("REPLACE_WITH_INSTRUCTOR_USER_ID", "teacher")
        .replace("REPLACE_WITH_POSTGRES_URI", "postgresql://example.org/db")
    )
    assert settings(course_root, url).postgres
