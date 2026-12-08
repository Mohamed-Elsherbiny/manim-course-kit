"""A code editor that runs Python in the learner's browser (Pyodide), as a Streamlit component.

The component is a static page (``frontend/index.html``, no build step). It runs the learner's code
and the exercise's tests in a Web Worker, so the Streamlit server never executes learner code. Only
the code and the test summary come back to the session (:func:`code_runner`).
"""

from __future__ import annotations

from pathlib import Path

_FRONTEND = Path(__file__).resolve().parent / "frontend"
_COMPONENT: list = []


def _component():
    if not _COMPONENT:
        import streamlit.components.v1 as components

        _COMPONENT.append(components.declare_component("course_kit_code_runner", path=str(_FRONTEND)))
    return _COMPONENT[0]


def code_runner(
    *,
    key: str,
    storage_key: str,
    code: str,
    starter: str,
    tests: str,
    names: list[str],
    runner: str,
    files: dict[str, str],
    packages: list[str],
    pyodide_url: str,
    labels: dict[str, str],
) -> dict | None:
    """Draw the editor; returns the last event ``{event, action, code, score, total, passed}`` or None.

    ``files`` maps file names to base64 content written next to the code before each run;
    ``storage_key`` names the editor's unsaved state in the tab's ``sessionStorage``.
    """
    return _component()(
        storage_key=storage_key,
        code=code,
        starter=starter,
        tests=tests,
        names=names,
        runner=runner,
        files=files,
        packages=packages,
        pyodide_url=pyodide_url,
        labels=labels,
        key=key,
        default=None,
    )
