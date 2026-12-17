"""Plan a fast-forward update of an existing Streamlit branch in a trusted checkout."""

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

from course_kit import deploy_cli
from course_kit.deploy_cli import HEADER, _write, guide
from course_kit.exercises import check
from course_kit.registry import available_parts, load_part
from course_kit.validate import validate_course


def _git(root, *args):
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise ValueError(f"Git {args[0]} failed. Check access, fetch the branch and verify a fast-forward is possible.")
    return result.stdout.rstrip("\n")


def _remote(root, url, ref):
    line = _git(root, "ls-remote", "--refs", "--", url, ref)
    sha, _, name = line.partition("\t")
    if name != ref or not re.fullmatch("[0-9a-f]{40,64}", sha):
        raise ValueError("Select an existing remote branch.")
    return sha


def _check_course(root, *, catalog=False):
    issues = [] if catalog else guide(root, None, action="check", emit=lambda *args: None)
    issues.extend(validate_course(root))
    if not issues:
        for part in available_parts(root):
            for chapter in load_part(part, root).chapters:
                for result in check(root, chapter):
                    issues.extend(result.problems())
    if issues:
        raise ValueError("\n".join(issues))


def catalog_profile(root: Path, *, prepare=False, committed=None):
    from course_kit.ui.catalog import catalog_entries, load_catalog

    # The console script lacks Streamlit's app-directory import path.
    sys.path.insert(0, str(root))
    try:
        _, courses = load_catalog(root / "catalog.toml")
    except (ImportError, AttributeError) as error:
        raise ValueError("Check catalog lab imports and runtime dependencies.") from error
    finally:
        sys.path.pop(0)
    entries = catalog_entries(courses)
    required = ["catalog.toml", "streamlit_app.py", "uv.lock", "pyproject.toml", "requirements.txt"]
    requirements = root / "requirements.txt"
    expected = deploy_cli._requirements(root)
    if prepare:
        if requirements.is_symlink() or (
            requirements.exists() and not requirements.read_text(encoding="utf-8").startswith(HEADER)
        ):
            raise ValueError("Back up custom root requirements before preparing the catalog.")
        _write(requirements, expected)
    if not requirements.is_file() or requirements.read_text(encoding="utf-8") != expected:
        raise ValueError("Run course-kit deploy prepare --catalog to refresh requirements.txt.")
    for spec, _ in entries.values():
        _check_course(spec.root, catalog=True)
        for folder in ("content", "src"):
            required.extend(
                path.relative_to(root).as_posix()
                for path in (spec.root / folder).rglob("*")
                if path.is_file() and (path.suffix == ".json" if folder == "content" else path.suffix == ".py")
            )
        for part in spec.parts:
            for chapter in load_part(part, spec.root).chapters:
                required.extend(
                    path.relative_to(root).as_posix()
                    for path in (chapter.video_path, chapter.caption_path, chapter.timing_path)
                )
    for name in required:
        path = root / name
        if not path.is_file() or (not path.stat().st_size and path.name != "__init__.py"):
            raise ValueError(f"Missing or empty catalog file: {name}")
        if committed is not None and name not in committed:
            raise ValueError(f"Missing from catalog commit: {name}")
    print(f"Checked {len(entries)} courses. Use streamlit_app.py and Python 3.12.")
    return 0


def publish(root: Path, approval: str | None, *, catalog=False):
    if _git(root, "rev-parse", "--show-prefix"):
        raise ValueError("Run publication from a course at the repository root.")
    branch = _git(root, "branch", "--show-current")
    if not branch:
        raise ValueError("Select the branch connected to the app.")
    ref = f"refs/heads/{branch}"
    url = _git(root, "remote", "get-url", "--push", "--all", "origin")
    if not re.fullmatch(r"(?:https://github.com/|git@github.com:)[\w.-]+/[\w.-]+", url):
        if "\n" in url or not Path(url).is_absolute() or not Path(url).is_dir():
            raise ValueError("Use one credential-free GitHub origin or an absolute local test repository.")
    head = _git(root, "rev-parse", "HEAD")
    previous = _remote(root, url, ref)
    _git(root, "merge-base", "--is-ancestor", previous, head)
    files = _git(root, "ls-tree", "-r", "--name-only", "-z", head).split("\0")
    history = _git(root, "log", "-m", "--no-renames", "--format=", "--name-only", "-z", f"{previous}..{head}").split(
        "\0"
    )
    if any(Path(name).name.lower() in {"secrets.toml", ".env"} for name in files + history):
        raise ValueError("Private settings found in the publication history. Remove them before pushing.")
    if catalog:
        catalog_profile(root, committed=set(files))
    else:
        _check_course(root)
    if _git(root, "status", "--porcelain") or head != _git(root, "rev-parse", "HEAD"):
        raise ValueError("Commit or remove pending changes and regenerate the plan.")
    if previous == head:
        print("Remote branch already points to", head)
        return 0
    digest = hashlib.sha256(json.dumps([url, ref, previous, head, catalog]).encode()).hexdigest()
    print("Destination", url, ref)
    print("Previous remote revision", previous)
    print("Proposed revision", head)
    print(_git(root, "log", "--oneline", f"{previous}..{head}"))
    print(_git(root, "diff", "--stat", previous, head))
    if not approval:
        option = " --catalog" if catalog else ""
        print(f"After reviewing all outgoing commits, run course-kit deploy publish{option} --approve", digest)
        return 0
    if approval != digest or _remote(root, url, ref) != previous:
        raise ValueError("Publication plan changed. Review the current plan again.")
    _git(root, "push", "--no-follow-tags", "--", url, f"{head}:{ref}")
    if _remote(root, url, ref) != head:
        raise ValueError("Could not verify the remote revision after push. Inspect GitHub before retrying.")
    print("Verified remote revision", head)
    print("Check the hosted build, playback, captions and accounts before recording a known-good revision.")
    return 0
