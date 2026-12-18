"""Local publishing assistant. Only approved profile files may be written."""

import argparse
import hashlib
from pathlib import Path

import streamlit as st

from course_kit import deploy_cli as deploy


class ProfileError(ValueError):
    """An actionable error safe to display in Studio."""


def plan(root: Path):
    cloud = root / "cloud"
    if cloud.is_symlink() or any(
        (cloud / f).is_symlink() for f in ("requirements.txt", "streamlit_app.py", "secrets.toml.example")
    ):
        raise ProfileError("Use regular files in the cloud directory.")
    if not (root / "streamlit_app.py").is_file():
        raise ProfileError("Add streamlit_app.py at the course root.")
    if not (root / "uv.lock").is_file():
        raise ProfileError("Run uv lock in the course directory.")
    files = {
        "streamlit_app.py": deploy.ENTRY,
        "secrets.toml.example": deploy.EXAMPLE,
        "requirements.txt": deploy._requirements(root),
    }
    changes = {}
    digest = hashlib.sha256(str(root).encode())
    for name, content in files.items():
        path = cloud / name
        old = path.read_text(encoding="utf-8") if path.exists() else None
        if old is not None:
            if name != "requirements.txt" or old == content:
                continue
            if not old.startswith(deploy.HEADER):
                raise ProfileError("Back up custom cloud/requirements.txt and reconcile it with pyproject.toml first.")
        changes[path] = content
        digest.update(repr((name, old, content)).encode())
    return changes, digest.hexdigest()


def panel(root: Path, editing: bool):
    mode = st.radio(
        "Where will learners study?", ["Personal", "Guest course", "Classroom", "Static website"], key=f"publish_{root}"
    )
    if mode == "Static website":
        from course_kit.studio.guided import share

        share(root, editing)
        return
    if mode == "Personal":
        st.caption("Use the local learner app for practice. No cloud accounts required.")
        st.code("uv run streamlit run streamlit_app.py", language="bash")
        return
    url = None
    codes = False
    if mode == "Classroom":
        st.caption("Enable classroom hooks and the classroom extra. Keep credentials in Streamlit Secrets.")
        value = st.text_input("App URL", placeholder="https://my-course.streamlit.app", key=f"url_{root}")
        if not value:
            return
        try:
            url = deploy.app_url(value)
        except argparse.ArgumentTypeError as error:
            st.error(str(error))
            return
        codes = st.checkbox("Use Supabase email codes (experimental)", key=f"codes_{root}")
        option = " --email-codes" if codes else ""
        st.code(f"course-kit deploy guide --classroom {url}{option}", language="bash")
    else:
        st.caption("Guest lessons require no database or Google OAuth setup.")
        st.code("course-kit deploy guide", language="bash")
    if not editing:
        st.info("Start Studio with --edit and enable editing to prepare files.")
        return
    key = f"preview_{root}_{url}_{codes}"
    try:
        preview = st.button("Preview cloud files", key="publish_preview")
        if preview:
            st.session_state.pop(key, None)
            st.session_state[key] = plan(root)
        if key not in st.session_state:
            return
        changes, digest = st.session_state[key]
        for path, content in changes.items():
            st.text(f"{'Update' if path.exists() else 'Create'} cloud/{path.name}")
            if path.name == "requirements.txt":
                st.caption("Runtime dependencies generated from uv.lock. Review locally before committing.")
            else:
                st.code(content, language="python" if path.suffix == ".py" else "toml")
        if changes:
            if not st.button(f"Write files · {digest[:12]}", key=f"publish_apply_{digest}"):
                return
            from course_kit.orchestration import active_job

            if active_job(str(root)):
                st.warning("Wait for the running course job to finish.")
                return
            if plan(root)[1] != digest:
                st.session_state.pop(key)
                st.warning("Files changed. Preview again before applying.")
                return
            (root / "cloud").mkdir(exist_ok=True)
            for path, content in changes.items():
                deploy._write(path, content)
            st.success("Local cloud files prepared.")
        st.session_state.pop(key)
        lines = []
        problems = deploy.guide(
            root, url, action="check", email_codes=codes, emit=lambda *items: lines.append(" ".join(items))
        )
        for line in lines:
            marker = "[classroom]" if codes else "[auth]"
            if line.startswith("Classroom setup") and marker in line:
                note, config = line.split(marker, 1)
                st.text(note)
                st.code(marker + config, language="toml")
            else:
                st.text(line)
        if url:
            st.caption("After configuring private settings locally, preview database migrations.")
            st.code(f"course-kit deploy database --classroom {url}", language="bash")
        if problems:
            for problem in problems:
                st.warning(problem)
        else:
            st.success("Local checks passed.")
        st.info("Review and push the approved files to GitHub. Select the branch and main file in Community Cloud.")
        st.link_button("Open Community Cloud", "https://share.streamlit.io/")
    except ProfileError as exc:
        st.error(str(exc))
    except (ValueError, KeyError, OSError):
        # Dependency export errors may contain private package URLs.
        st.error("Could not prepare files. Check Git, uv and the lock file locally.")
