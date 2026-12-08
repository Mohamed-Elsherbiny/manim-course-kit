---
name: add-course-part
description: "End-to-end workflow for adding a new part (or a first part) to a course-kit course: specification, content, numerical core, scenes, narration, activities, tests, media and review. Use when asked to create, plan or build a new course part, module or unit of chapters."
---

# Add a course part

A part is about nine 1.5–2.5 minute video chapters and about seven activities, delivered as
*Predict → Watch → Explore → Reflect*. Build it in this order; each step names the skill that
details it. Do not start code before the specification exists and the user has reviewed it.

1. **Specify** (skill `spec-course-part`): write `docs/<part>_specification.md` and get it reviewed.
2. **Register**: add `"<part>": "Part N: Short title"` to `parts` in `content/course.json`, create
   `content/<part>/lesson.json` and `content/<part>/narration/`, and `animations/<part>.py`.
   Choose chapter ids that are unique across the course (for example `P02S01`, activity `P02A01`).
3. **Numerical core**: add modules under `src/<course package>/core/` (no Streamlit/Manim imports),
   with seeded, fingerprinted experiment configurations and unit tests in `tests/test_<part>_core.py`.
   Add `src/<course package>/course/<part>.py` for the standard datasets, fits and pipelines that the
   activities, scenes and data script share. Add `scripts/generate_<part>_data.py` writing learner
   and teacher files under `data/generated/<part>/` plus `write_scripts("<part>")`.
4. **Narration and lesson content** (skill `author-narration`): the part's `strategy` and the
   chapter fields it needs (`docs/pedagogical_strategies.md`; by default predictions and
   reflections), cues, activities with `try_this`/`teacher_notes`, glossary, knowledge check,
   next preview.
5. **Scenes** (skill `author-manim-scene`): one `NarratedScene` subclass per chapter.
6. **Activities** (skill `build-activity`): one lab function per activity, registered in
   `render_lab`, with AppTest tests in `tests/test_app_<part>.py`. Chapters that teach a method
   learners should implement get coding `exercises` (skill `build-exercise`).
7. **Media** (skill `render-and-package`): generate narration, render drafts, inspect frames,
   render finals, package, run the media tests.
8. **Review** (skill `review-course-part`): learner and teacher walkthrough, status document.

Definition of done: `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .`
pass; every chapter has a packaged narrated video whose captions match the narration; the
app shows every page of the part without exceptions in learner and teacher mode; the README lists
the part (chapters table, commands) and the specification and status documents exist.
