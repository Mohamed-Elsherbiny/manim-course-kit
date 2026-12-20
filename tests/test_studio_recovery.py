import asyncio
import subprocess

from streamlit.testing.v1 import AppTest

from course_kit.studio import recovery
from course_kit.studio.launch import EDIT_ENV


def test_retry(tmp_path, monkeypatch):
    monkeypatch.setenv(EDIT_ENV, "1")
    monkeypatch.setattr(recovery.Path, "home", lambda: tmp_path)
    job = tmp_path / "Course Kit/lesson-test"
    (job / "materials").mkdir(parents=True)
    (job / "materials/brief.md").write_text("Title: Example")
    (job / "course/content").mkdir(parents=True)
    (job / "course/content/course.json").write_text("{}")
    (job / "build.log").write_text("stopped: model unavailable")

    async def models():
        return ["example-model"]

    monkeypatch.setattr(recovery, "discover", models)
    at = AppTest.from_string("from course_kit.studio.recovery import history\nhistory()").run()
    assert at.selectbox[-1].options == ["Configured default", "Auto", "example-model"]
    calls = []
    monkeypatch.setattr(subprocess, "Popen", lambda cmd, **kw: calls.append(cmd))
    at.button[-1].click().run()
    assert not at.exception and calls[0][-1] == "--model=" and str(job / "course") in calls[0]
    assert not recovery.failed_jobs()
    recovery.retry(job, "example-model")
    assert calls[-1][-1] == "--model=example-model"


def test_list(monkeypatch):
    async def fake(*args, **kw):
        stream = asyncio.StreamReader()
        body = b'{"id":1,"result":{"models":[{"id":"test"}]}}'
        stream.feed_data(f"Content-Length: {len(body)}\r\n\r\n".encode() + body)

        class Proc:
            stdout = stream
            returncode = 0

            async def wait(self):
                pass

            @property
            def stdin(self):
                return self

            def close(self):
                pass

            def write(self, data):
                assert b"models.list" in data

            async def drain(self):
                pass

        return Proc()

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake)
    assert asyncio.run(recovery.discover()) == ["test"]
