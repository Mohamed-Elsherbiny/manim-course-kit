import subprocess

import pytest
from test_authoring import _course

from course_kit import deploy_cli
from course_kit.cli import main
from course_kit.registry import load_part


def test_publish_local_remote(tmp_path, monkeypatch, capsys):
    root = _course(tmp_path)
    monkeypatch.setenv("COURSE_ROOT", str(root))
    monkeypatch.setattr(deploy_cli, "_requirements", lambda root: deploy_cli.HEADER + "streamlit==1.51\n")
    remote = tmp_path / "remote.git"

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

    git("init", "-b", "course")
    git("config", "user.email", "test@example.org")
    git("config", "user.name", "Test")
    git("init", "--bare", str(remote))
    git("remote", "add", "origin", str(remote))
    (root / "streamlit_app.py").write_text("pass")
    (root / "uv.lock").touch()
    for ch in load_part("demo", root).chapters:
        for path in (ch.video_path, ch.caption_path, ch.timing_path):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"fixture")
    assert main(["deploy", "prepare"]) == 0
    git("add", ".")
    git("commit", "-m", "initial")
    git("push", "origin", "course")
    before = git("rev-parse", "HEAD")
    script = root / "streamlit_app.py"
    script.write_text("# revised")
    cmd = ["deploy", "publish"]
    assert main(cmd) == 1
    git("commit", "-am", "revision")
    assert main(cmd) == 0
    digest = capsys.readouterr().out.split("--approve ")[-1].strip()
    assert len(digest) == 64
    script.write_text("# revised again")
    git("commit", "-am", "another revision")
    assert main(cmd + ["--approve", digest]) == 1
    assert git("ls-remote", "origin", "refs/heads/course").startswith(before)
    assert main(cmd) == 0
    digest = capsys.readouterr().out.split("--approve ")[-1].strip()
    assert main(cmd + ["--approve", digest]) == 0
    assert git("ls-remote", "origin", "refs/heads/course").startswith(git("rev-parse", "HEAD"))
    assert main(cmd) == 0
    git("revert", "--no-edit", "HEAD")
    git("revert", "--no-edit", "HEAD~2")
    assert git("rev-parse", "HEAD^{tree}") == git("rev-parse", before + "^{tree}")
    assert main(cmd) == 0
    digest = capsys.readouterr().out.split("--approve ")[-1].strip()
    assert main(cmd + ["--approve", digest]) == 0
    assert git("ls-remote", "origin", "refs/heads/course").startswith(git("rev-parse", "HEAD"))
    (root / ".env").write_text("example")
    git("add", "-f", ".env")
    git("commit", "-m", "mistake")
    git("rm", ".env")
    git("commit", "-m", "remove")
    assert main(cmd) == 1
    assert "Private settings" in capsys.readouterr().out


def test_catalog_profile(tmp_path, monkeypatch, capsys):
    import json

    from course_kit.publication import catalog_profile

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(deploy_cli, "_requirements", lambda root: deploy_cli.HEADER + "streamlit==1.51\n")
    (tmp_path / "streamlit_app.py").write_text("pass")
    (tmp_path / "test_publish_lab.py").write_text("def render_lab(activity): pass")
    (tmp_path / "uv.lock").write_text("fixture")
    (tmp_path / "pyproject.toml").write_text("[project]")
    manifest = ""
    for name in ["first", "second"]:
        root = _course(tmp_path, name)
        (root / "src").mkdir(exist_ok=True)
        (root / "src/__init__.py").touch()
        meta = root / "content/course.json"
        meta.write_text(json.dumps(dict(json.loads(meta.read_text(encoding="utf-8")), course_id=name)))
        manifest += f'[[courses]]\nroot = "{name}"\nlabs = "test_publish_lab"\n'
        for ch in load_part("demo", root).chapters:
            for path in (ch.video_path, ch.caption_path, ch.timing_path):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"fixture")
    (tmp_path / "catalog.toml").write_text(manifest)
    assert main(["deploy", "prepare", "--catalog"]) == 0
    assert main(["deploy", "check", "--catalog"]) == 0
    committed = {p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*")}
    committed.remove(path.relative_to(tmp_path).as_posix())

    with pytest.raises(ValueError, match="Missing from catalog commit: second"):
        catalog_profile(tmp_path, committed=committed)
    path.unlink()
    assert main(["deploy", "check", "--catalog"]) == 1
    assert "Missing or empty catalog file: second" in capsys.readouterr().out
