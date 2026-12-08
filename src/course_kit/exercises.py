"""Coding exercises: the shared test runner, an authoring-time check in CPython and Jupyter notebooks.

A chapter's ``exercises`` (``content_schema.SHAPES['exercises']``) are written by the course and run
by learners in their browser (Pyodide, :mod:`course_kit.ui.code_runner`). The same test runner
(:data:`RUNNER`) runs there, in the exported notebooks (:func:`notebook`) and in :func:`check`, which
authors and course tests use to prove that every solution passes its tests and every starter does not.

Standard library only. Nothing here runs learner or course code on import; :func:`run` executes code
in this process, so it is for the course's own content (authoring and tests), never for learner input.
"""

from __future__ import annotations

import ast
import base64
import contextlib
import io
import json
import os
import sys
import tempfile
import traceback
import warnings
from dataclasses import dataclass
from pathlib import Path

from course_kit.content_schema import resolve_exercise_data
from course_kit.registry import ChapterSpec

# Runs the named test functions of a namespace; executed as is in Pyodide, notebooks and CPython.
RUNNER = """
def _course_kit_run_tests(namespace, names):
    results = []
    for name in names:
        func = namespace.get(name)
        if not callable(func):
            results.append([name, False, "the test function is missing"])
            continue
        try:
            func()
        except AssertionError as exc:
            results.append([name, False, str(exc) or "assertion failed"])
        except Exception as exc:
            results.append([name, False, f"{type(exc).__name__}: {exc}"])
        else:
            results.append([name, True, ""])
    return results
"""
CODE_FILE, TESTS_FILE = "<your code>", "<tests>"


def check_names(tests: str) -> list[str]:
    """The top-level ``test_*`` functions of an exercise's tests, in order."""
    tree = ast.parse(tests)
    return [n.name for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]


def data_files(root: Path, exercise: dict) -> dict[str, bytes]:
    """File name -> content of an exercise's ``data`` (paths under ``data/``; see ``validate``)."""
    files = {}
    for ref in exercise.get("data", ()):
        path = resolve_exercise_data(Path(root), ref)
        files[path.name] = path.read_bytes()
    return files


# --------------------------------------------------------------------------- authoring-time check (CPython)


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    message: str = ""


@dataclass(frozen=True)
class RunResult:
    """One run of code then tests: the test results, or the error that stopped the run."""

    results: tuple[CheckResult, ...]
    error: str = ""
    output: str = ""

    @property
    def passed(self) -> bool:
        return not self.error and bool(self.results) and all(r.passed for r in self.results)

    @property
    def score(self) -> int:
        return sum(r.passed for r in self.results)


def run(root: Path, exercise: dict, code: str) -> RunResult:
    """Run ``code`` then the exercise's tests in this process, in a temporary folder with its data files.

    Only for the course's own code (starter and solution): it is not isolated from this process.
    """
    names = check_names(exercise["tests"])
    files = data_files(root, exercise)
    os.environ.setdefault("MPLBACKEND", "Agg")
    out = io.StringIO()
    here = os.getcwd()
    namespace: dict = {"__name__": "__main__"}
    with tempfile.TemporaryDirectory() as tmp:
        for name, content in files.items():
            (Path(tmp) / name).write_bytes(content)
        os.chdir(tmp)
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), warnings.catch_warnings():
                warnings.filterwarnings("ignore", message=".*non-interactive.*")
                exec(compile(code, CODE_FILE, "exec"), namespace)
                exec(compile(exercise["tests"], TESTS_FILE, "exec"), namespace)
                runner: dict = {}
                exec(RUNNER, runner)
                raw = runner["_course_kit_run_tests"](namespace, names)
        except (Exception, SystemExit):
            return RunResult((), _error(), out.getvalue())
        finally:
            os.chdir(here)
            if "matplotlib.pyplot" in sys.modules:
                sys.modules["matplotlib.pyplot"].close("all")
    return RunResult(tuple(CheckResult(*r) for r in raw), "", out.getvalue())


def _error() -> str:
    etype, value, tb = sys.exc_info()
    frames = [f for f in traceback.extract_tb(tb) if f.filename in (CODE_FILE, TESTS_FILE)]
    return "".join(traceback.format_list(frames) + traceback.format_exception_only(etype, value)).rstrip()


@dataclass(frozen=True)
class ExerciseCheck:
    """An exercise is sound when its solution passes every test and its starter fails at least one."""

    chapter_id: str
    exercise_id: str
    solution: RunResult
    starter: RunResult

    @property
    def ok(self) -> bool:
        return self.solution.passed and not self.starter.passed

    def problems(self) -> list[str]:
        where = f"{self.chapter_id} exercise {self.exercise_id}"
        found = []
        if self.solution.error:
            found.append(f"{where}: the solution raises an error:\n{self.solution.error}")
        for r in self.solution.results:
            if not r.passed:
                found.append(f"{where}: the solution fails {r.name}: {r.message}")
        if not self.solution.error and not self.solution.results:
            found.append(f"{where}: the tests define no test_ function")
        if self.starter.passed:
            found.append(f"{where}: the starter code already passes every test")
        return found


def check(root: Path, ch: ChapterSpec) -> list[ExerciseCheck]:
    """Run every exercise of a chapter with its solution and with its starter (course content only)."""
    return [
        ExerciseCheck(ch.id, ex["id"], run(root, ex, ex["solution"]), run(root, ex, ex["starter"]))
        for ex in ch.exercises
    ]


# --------------------------------------------------------------------------- notebooks


def _cell(kind: str, text: str) -> dict:
    cell = {"cell_type": kind, "metadata": {}, "source": text.rstrip("\n").splitlines(keepends=True)}
    if kind == "code":
        cell |= {"execution_count": None, "outputs": []}
    return cell


def _data_cell(files: dict[str, bytes]) -> str:
    encoded = {name: base64.b64encode(content).decode("ascii") for name, content in files.items()}
    return (
        "import base64, pathlib\n\n"
        f"_FILES = {json.dumps(encoded, indent=1)}\n"
        "for _name, _data in _FILES.items():\n"
        "    if not pathlib.Path(_name).exists():\n"
        "        pathlib.Path(_name).write_bytes(base64.b64decode(_data))\n"
    )


def _check_cell(tests: str, texts: dict[str, str]) -> str:
    names = check_names(tests)
    return (
        f"{tests.rstrip()}\n\n{RUNNER.strip()}\n\n\n"
        f"_results = _course_kit_run_tests(globals(), {names!r})\n"
        "for _name, _ok, _message in _results:\n"
        '    print(("✔ " if _ok else "✘ ") + _name + ("" if _ok else ": " + _message))\n'
        f"print({texts['nb_summary']!r}.format(score=sum(r[1] for r in _results), total=len(_results)))\n"
    )


def notebook(root: Path, ch: ChapterSpec, texts: dict[str, str], *, solutions: bool = False) -> dict:
    """The chapter's exercises as a Jupyter notebook (nbformat 4): prompt, code cell, check cell.

    Data files are embedded, so the notebook runs anywhere (Jupyter, JupyterLite, Colab). ``texts``
    is the app-text table of the course language (``course_kit.ui.i18n.table``).
    """
    cells = [_cell("markdown", f"# {ch.id} · {ch.title}\n\n{ch.objective}\n\n{texts['nb_intro']}")]
    for i, ex in enumerate(ch.exercises, start=1):
        text = f"## {i}. {ex['title']}\n\n{ex['prompt']}"
        if ex.get("packages"):
            text += "\n\n" + texts["nb_packages"].format(packages=", ".join(ex["packages"]))
        for hint in ex.get("hints", ()):
            text += f"\n\n<details><summary>{texts['code_hint']}</summary>\n\n{hint}\n\n</details>"
        cells.append(_cell("markdown", text))
        files = data_files(root, ex)
        if files:
            cells.append(_cell("code", _data_cell(files)))
        cells.append(_cell("code", ex["solution"] if solutions else ex["starter"]))
        cells.append(_cell("code", _check_cell(ex["tests"], texts)))
    return {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 4,
    }


def notebook_text(root: Path, ch: ChapterSpec, texts: dict[str, str], *, solutions: bool = False) -> str:
    return json.dumps(notebook(root, ch, texts, solutions=solutions), indent=1, ensure_ascii=False) + "\n"
