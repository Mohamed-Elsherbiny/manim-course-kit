# ADR 0010: Coding exercises that run in the learner's browser

Status: accepted (awaiting review) · 2026-12-08

## Context

Activities are course-written Streamlit labs. Learners change sliders and press buttons; the only
free input is written text, which they check themselves (ADR 0009). Courses such as system
identification must also teach learners to **implement** the methods in Python. That needs a
place to write code, run it, see output and plots, and get feedback on whether it is right. These
are the parts of a Jupyter notebook that matter for practice.

Constraints:

- The learner app must stay safe to host: the Streamlit process runs the course's own code and
  must not execute arbitrary learner code. A sandbox on the server would be a new security
  boundary to maintain.
- Every learner answer stays in the session (ADR 0009); there is no grading service.
- Existing courses and `pwer` must not change (scripts, app, validation output).
- Content stays declarative and checkable by `course-kit validate` without running anything.

## Decision

1. **Exercises are content: an optional chapter field `exercises`, valid in every strategy.**
   - Shape: `[{id, title, prompt, starter, solution, tests, hints?, data?, packages?}]`.
     `tests` is Python that defines top-level `test_*` functions; their `assert` messages are the
     learner's feedback.
   - Every strategy gets an optional step `code:code:exercises?` after its activity step. It is
     shown only when the chapter sets the field, so pages without exercises are unchanged.
   - The field is a trailing dataclass field (`ChapterSpec.exercises`, `LessonInfo.exercises`) with
     an empty default. It is a strategy field, so it is editable through proposals (`EDITABLE`)
     and Studio shows it, and `defaulted` is unchanged for existing chapters.
   - `course.json` gains an optional `pyodide_url`.
   - `SCHEMA_VERSION` stays 1.

2. **Learner code runs in the learner's browser, never on the server.**
   - `course_kit.ui.code_runner` is a Streamlit component: one static `index.html`, with the
     component messages implemented by hand, so there is no Node build.
   - Code runs in a module Web Worker with Pyodide, which provides the standard library, NumPy,
     SciPy, Matplotlib and pandas; `packages` lists extra packages for micropip.
   - **Stop** terminates the worker, which ends infinite loops.
   - Run shows stdout, errors (traceback frames limited to the learner's code) and Matplotlib
     figures. Check runs the learner's code, then the tests in the same namespace, through a
     single runner (`course_kit.exercises.RUNNER`) shared with notebooks and the CPython check.
   - CodeMirror is loaded from the CDN when available, with a plain text area as the fallback.

3. **Only the code and the check summary return to the session.**
   - The component returns `{event, action, code, score, total, passed}`. The session keeps the
     code, the attempts, the last score and whether the exercise was passed. Hints are always
     visible.
   - The solution unlocks after the first check, and teacher mode shows it at once.
   - The progress summary and the instructor guide list the exercises.
   - Unsaved edits and the last result live in the tab's `sessionStorage`. Streamlit recreates a
     component's iframe when elements above it change, and this lets a recreated editor show the
     same state.
   - The app shell's scroll script now always occupies one slot, so the first rerun after a page
     change does not recreate the iframes.

4. **Authors prove exercises in CPython; validation never runs code.**
   - `validate` checks the shape and parses `starter`, `solution` and `tests` with `ast`. It
     requires a `test_` function and unique ids. `data` files must exist under `data/`, with the
     `sources` path rules, within `EXERCISE_DATA_LIMIT`.
   - `course-kit exercises check` (`course_kit.exercises.check`) runs each solution, which must
     pass, and each starter, which must fail, in the course environment. Generated courses run the
     same check in `tests/test_exercises.py`; it executes only the course's own content.

5. **Notebooks are a second way to work.** The app's download button and `course-kit exercises
   notebooks` build nbformat-4 notebooks. Each has the prompt, the starter (or the solution) and
   a check cell with the tests and the shared runner, with data files embedded. They run in
   Jupyter, JupyterLite or Colab with no course-kit installed.

6. **The factory writes exercises.**
   - `--exercises auto|always|never` is stored like `--strategy`. `auto`, the default, asks for
     exercises in chapters that teach a method learners should implement.
   - The chapter prompt includes `factory/prompts/exercises.md`.
   - The template has a `build-exercise` skill and an example exercise on S01. Its `dev` group adds
     Matplotlib and pandas so `exercises check` can run what the browser runs.

## Consequences

- The learner app now makes its first network request outside Streamlit: the first Run downloads
  Pyodide (about 10 to 20 MB, then cached by the browser) and CodeMirror from jsDelivr. Offline
  classrooms set `pyodide_url` to a copy served next to the app; without CodeMirror the editor is a
  text area.
- Tests are visible in the page source. Exercises are practice with immediate feedback, not exams;
  results are self-reported like the rest of the session.
- The kit's tests use AppTest, which cannot run the browser component. They cover the Python side:
  step order, session handling, notebooks, the CPython check, validation, CLI and factory prompts.
  The component was verified in headless Chrome: run, check, errors, figures, stop and navigation.
- Pyodide's package set is not CPython's: exercise code is limited to libraries Pyodide provides
  or pure-Python wheels. Course code (the course package) is not available in the browser.
- Out of scope: server-side execution for local installs, persistent learner workspaces, a shared
  kernel across cells, and grading or storage of results (an LMS concern).
