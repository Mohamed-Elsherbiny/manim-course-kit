# Changelog

## 1.1.0rc1 · GitHub preview

Try Guided Studio with manual chat mode, reusable illustrations, scene duplication and undo, caption previews and recording review. Explore the learning cards and practice prompts. The source archive includes read-only checks for migration, publication, offline narration and external media. See [installation and limitations](docs/preview.md).

## 1.0.0 · Stable core on GitHub

- Pin newly generated courses to the GitHub release. See [installation and migration](docs/v1.md).
- Align caption geometry, add a separate instructor submission export and freeze the v1 compatibility contract.
- Verify six paired drafts, Moodle import, the upgrade render, browser playback and disposable Supabase Auth.
- Track experimental hosted and provider integrations under 1.1.

## 1.0.0rc1 · GitHub prerelease

- Optional classroom and catalog support, deployment planning and recovery.
- Canva and Manim storyboards, scientific figures, frame review and Studio controls.
- Learner predictions, transcript evidence, instructor metrics and distribution tools.
- See the [release guide](docs/release.md) for migration steps and outstanding verification.

## 0.3.0

- Coding exercises (ADR 0010): an optional chapter field `exercises`, available in every strategy,
  adds a **Code it** step. Learners write Python that runs in their browser (Pyodide), see its
  output and plots, and check it against exercise tests, with hints and a solution after the first
  check. Each chapter's exercises also download as a Jupyter notebook.
- New commands: `course-kit exercises check` (every solution passes, every starter fails) and
  `course-kit exercises notebooks`.
- `course.json` gains an optional `pyodide_url`; `validate` checks exercises without running them.
- Factory: `--exercises auto|always|never`. The template has a `build-exercise` skill, an example
  exercise and `tests/test_exercises.py`, and its `dev` group adds Matplotlib and pandas.
- The app shell's scroll-to-top script no longer shifts the page's elements, which recreated
  embedded components on the first rerun after a page change, and no longer fails when it runs a
  second time.

## 0.2.0

First public release, on PyPI as `manim-course-kit` (import `course_kit`, command `course-kit`).

- Engine: content registry, offline narration (Kokoro-82M), scene timing, video packaging and the
  Streamlit lesson app shell with pedagogical strategies.
- Course factory (`course-kit new | revise | build`), the authoring services, the educational tool
  registry, orchestration (plans, jobs, change sets) and Course Studio.
- The Copier template can depend on the engine from PyPI (`course_kit_source: pypi`), a local
  checkout (`path`) or a Git repository (`git`).
- Breaking: courses that depend on `course-kit` by path or Git need to rename the dependency to
  `manim-course-kit` (see "Installation" in README.md).
