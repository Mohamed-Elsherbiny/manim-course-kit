# Changelog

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
