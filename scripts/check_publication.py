"""Read-only local preflight for an existing single-course origin branch."""

import argparse
import json
import os
import re
import subprocess
from pathlib import Path

REQUIRED = ("cloud/streamlit_app.py", "cloud/requirements.txt", "streamlit_app.py", "content/course.json")


def git(root, *args):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        env.pop(name, None)
    result = subprocess.run(
        ["git", "-c", "core.fsmonitor=false", *args],
        cwd=root,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=30,
    )
    if result.returncode:
        raise ValueError("Check local Git history, tracking configuration and commit ancestry.")
    return result.stdout.decode("utf-8", errors="replace").rstrip("\r\n")


def revision(root, ref):
    return git(root, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}")


def inspect(root, branch, rollback):
    if git(root, "rev-parse", "--show-prefix"):
        raise ValueError("Run from the root of the course repository.")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._/-]*", branch):
        raise ValueError("Use a plain deployment branch name.")
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", rollback):
        raise ValueError("Supply the full known-good commit ID.")
    ref = "refs/heads/" + branch
    tracking = "refs/remotes/origin/" + branch
    if git(root, "symbolic-ref", "--quiet", "HEAD") != ref:
        raise ValueError("Checkout does not match the requested deployment branch.")
    if git(root, "rev-parse", "--symbolic-full-name", "@{upstream}") != tracking:
        raise ValueError("Expected the matching branch on origin.")
    pull = git(root, "remote", "get-url", "--all", "origin")
    push = git(root, "remote", "get-url", "--push", "--all", "origin")
    if not pull or pull != push or "\n" in pull:
        raise ValueError("Review differing or multiple origin destinations.")
    head = revision(root, "HEAD")
    upstream = revision(root, tracking)
    if revision(root, rollback) != rollback:
        raise ValueError("Rollback must identify a commit.")
    git(root, "merge-base", "--is-ancestor", rollback, upstream)
    git(root, "merge-base", "--is-ancestor", upstream, head)
    for commit in {head, rollback}:
        for path in REQUIRED:
            obj = commit + ":" + path
            if git(root, "cat-file", "-t", obj) != "blob" or not int(git(root, "cat-file", "-s", obj)):
                raise ValueError("Missing or empty course input in candidate or rollback.")
    ahead = int(git(root, "rev-list", "--count", upstream + ".." + head))
    if git(root, "status", "--porcelain=v1", "--untracked-files=all", "--ignore-submodules=none"):
        raise ValueError("Review staged, unstaged or untracked changes.")
    if revision(root, "HEAD") != head or revision(root, tracking) != upstream:
        raise ValueError("A revision changed during review. Run again.")
    return {
        "candidate": head,
        "cached_upstream": upstream,
        "rollback": rollback,
        "commits_ahead": ahead,
        "remote_contacted": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("course", type=Path)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--rollback", required=True)
    args = parser.parse_args()
    try:
        report = inspect(args.course, args.branch, args.rollback)
    except ValueError as exc:
        print(str(exc))
        return 1
    except (OSError, subprocess.SubprocessError):
        print("Local Git unavailable, checkout inaccessible or check timed out.")
        return 2
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
