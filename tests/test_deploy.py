from subprocess import CompletedProcess

import pytest

from course_kit import deploy_cli
from course_kit.cli import main
from course_kit.registry import available_parts, load_part


def test_cloud_profile(course_root, monkeypatch, capsys):
    (course_root / "streamlit_app.py").write_text("pass")
    (course_root / "uv.lock").touch()
    cloud = course_root / "cloud"

    def export(cmd, **kwargs):
        assert "--no-default-groups" in cmd and "--locked" in cmd and "--no-emit-project" in cmd
        assert kwargs["cwd"] == course_root
        return CompletedProcess(cmd, 0, "streamlit==1.50.0\n", "")

    monkeypatch.setattr(deploy_cli.subprocess, "run", export)
    assert main(["deploy", "check"]) == 1
    assert not cloud.exists()
    assert main(["deploy", "init"]) == 0
    assert main(["deploy", "prepare"]) == 1
    assert "Render demo/D01" in capsys.readouterr().out
    for part in available_parts(course_root):
        for chapter in load_part(part, course_root).chapters:
            for path in (chapter.video_path, chapter.caption_path, chapter.timing_path):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"fixture")
    assert main(["deploy", "check"]) == 0
    requirements = cloud / "requirements.txt"
    before = requirements.stat().st_mtime_ns
    assert main(["deploy", "prepare"]) == 0
    assert requirements.stat().st_mtime_ns == before
    requirements.write_text("custom")
    assert main(["deploy", "prepare"]) == 1
    assert requirements.read_text() == "custom"


@pytest.mark.parametrize("line", ["manim==0.22.1", "pycairo==1.29", "-e ../course-kit", "lib @ file:///tmp/lib"])
def test_cloud_rejects_authoring_or_local_packages(course_root, monkeypatch, line):
    monkeypatch.setattr(deploy_cli.subprocess, "run", lambda *a, **kw: CompletedProcess([], 0, line, ""))
    with pytest.raises(ValueError):
        deploy_cli._requirements(course_root)


def test_guided_deployment(course_root, monkeypatch, capsys):
    import subprocess
    import tomllib

    def git(*args):
        subprocess.run(["git", *args], cwd=course_root, check=True, capture_output=True)

    git("init", "-b", "course")
    git("remote", "add", "origin", "git@github.com:example/demo.git")
    monkeypatch.setattr(deploy_cli, "_requirements", lambda root: deploy_cli.HEADER + "psycopg==3.2\nauthlib==1.5\n")
    (course_root / "streamlit_app.py").write_text("from course_kit.classroom.ui import classroom_hooks")
    (course_root / "uv.lock").touch()
    (course_root / ".gitignore").write_text("/assets/video/\n")
    for part in available_parts(course_root):
        for chapter in load_part(part, course_root).chapters:
            for path in (chapter.video_path, chapter.caption_path, chapter.timing_path):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"fixture")
    assert main(["deploy", "guide"]) == 1
    assert "Guest lessons" in capsys.readouterr().out
    git("add", ".")
    git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-m", "fixture")
    assert main(["deploy", "guide"]) == 1
    assert "Missing from HEAD — assets/video/" in capsys.readouterr().out
    git("add", "-f", "assets/video")
    git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-m", "videos")
    assert main(["deploy", "guide", "--classroom", "https://example.streamlit.app/"]) == 0
    out = capsys.readouterr().out
    assert "Repository example/demo\nBranch course" in out
    config = tomllib.loads(out[out.index("[auth]") : out.index("Apply the classroom")])
    assert config["auth"]["redirect_uri"] == "https://example.streamlit.app/oauth2callback"
    assert deploy_cli.load_course(course_root).course_id in config["classroom"]["reviewers"]


def test_reject_invalid_callback():
    with pytest.raises(SystemExit):
        main(["deploy", "guide", "--classroom", "https://example.streamlit.app.evil.test/"])


def test_database_setup(course_root, tmp_path, capsys, monkeypatch):
    from course_kit.classroom.service import Database
    from course_kit.registry import load_course

    db = tmp_path / "setup.sqlite"
    private = course_root / ".streamlit/secrets.toml"
    private.parent.mkdir(exist_ok=True)
    config = f"""
[auth]
redirect_uri = "http://localhost:8501/oauth2callback"
client_id = "client"
client_secret = "never-print-me"
cookie_secret = "cookie"
server_metadata_url = "https://example.org/discovery"
[classroom]
database_url = '{db}'
[[classroom.reviewers."{load_course(course_root).course_id}"]]
issuer = "https://example.org"
subject = "teacher"
"""
    private.write_text(config)
    cmd = ["deploy", "database"]
    assert main(cmd) == 0
    assert not db.exists()
    assert main(cmd + ["--classroom", "https://demo.streamlit.app", "--apply"]) == 1
    assert not db.exists()
    assert main(cmd + ["--apply"]) == 0
    assert Database(db).pending() == []
    assert main(cmd + ["--apply"]) == 0
    db.unlink()
    private.write_text(config.replace("teacher", "REPLACE_WITH_INSTRUCTOR_SUBJECT"))
    assert main(cmd + ["--apply"]) == 1
    assert not db.exists()
    private.write_text(
        config.replace(str(db), "postgresql://user:never-print-me@example.org/db").replace(
            "http://localhost:8501", "https://demo.streamlit.app"
        )
    )

    def fail(self):
        raise RuntimeError(self.location)

    monkeypatch.setattr(Database, "pending", fail)
    assert main(cmd + ["--classroom", "https://demo.streamlit.app"]) == 1
    out = capsys.readouterr().out
    assert "Database check failed" in out and "never-print-me" not in out
