# Copilot instructions for this course

This repository is a narrated, interactive course built on **course-kit**: pre-rendered Manim
videos (one beat per narration cue, offline Kokoro voice, WebVTT captions) and a Streamlit app in
which every chapter follows *Predict → Watch → Explore → Reflect*. Subject-specific rules live in
`.github/instructions/*.instructions.md`; step-by-step workflows live in `.github/skills/`.

## Fixed technology choices (do not substitute)

- Python 3.12 managed with **uv** (`uv sync --all-groups`, `uv run ...`). Never use pip directly.
- **Manim Community Edition** only (never ManimGL), LaTeX for `MathTex`, PyAV (bundled with Manim)
  for packaging. **Streamlit** for the app, **Plotly** for interactive charts.
- **Kokoro-82M** offline narration through `course-kit narrate`; no cloud TTS, no paid services.
- **pytest** and **ruff** for checks; Streamlit `AppTest` for app tests.
- The `course-kit` command runs every authoring step: `check`, `scripts`, `narrate`, `render`,
  `package`, `probe`, `frames`, `exercises`; the factory commands `new`, `revise`, `build` and `progress` drive
  Copilot through the skills below.

## Architecture

- `src/<course package>/core/` is the shared numerical core. It must not import Streamlit, Manim
  or course-kit. The app and the videos both use it, so they show the same data and numbers.
- `src/<course package>/course/partNN.py` holds per-part glue (standard datasets, fits, pipelines)
  shared by the activities, the scenes and the data scripts.
- `src/<course package>/ui/` holds the activities; `ui/labs.py` exposes `render_lab(activity_id)`,
  which `streamlit_app.py` passes to `course_kit.ui.app.run`.
- `animations/<part>.py` holds one `NarratedScene` subclass per chapter; each sets `part_id` and
  `chapter_id` and records the datasets it shows with `record_experiment`.
- Content lives in `content/`: `course.json` (title, parts), `<part>/lesson.json` (chapters,
  activities, knowledge check, glossary) and `<part>/narration/<chapter>.json` (cues). Register a
  new part in `content/course.json`.
- The app never runs Manim, TeX, encoding or speech synthesis, and never imports
  `course_kit.narration` or `course_kit.video`.

## Content rules

- Each activity in `lesson.json` needs `try_this` (learner prompts) and `teacher_notes`; each part
  needs `learning_outcomes`, `glossary`, `next_preview` and a `knowledge_check` whose
  `closing_prompt` has two `___` blanks. Every reflection and knowledge-check question has a
  `correct` index and an `explanation`.
- A part's `strategy` (`pwer` by default, or `poe`, `inquiry`, `worked_examples`, `problem_based`,
  `project_based`, `mastery`) decides the steps of its chapter pages and the fields each chapter
  needs; see `docs/pedagogical_strategies.md`. `course-kit validate` reports missing fields.
- Optional chapter `exercises` (any strategy) add a *Code it* step: learners write Python that runs
  in their browser (Pyodide) and is checked by hidden tests; see the skill `build-exercise`.
  `uv run course-kit exercises check` (and `tests/test_exercises.py`) runs every solution and
  starter; exercise code uses only the standard library, NumPy, SciPy, Matplotlib or pandas.
- Optional chapter metadata, checked by `course-kit validate` when present: `sources` (files under
  `sources/` the chapter uses, for example `sources/md/notes.md.md`), `prerequisites` (ids of
  earlier chapters) and `experiments` (the course's own experiment keys, as recorded by the scenes).
- Narration `text` is plain, speakable prose: no LaTeX, symbols or markup. Equations go in
  `equations`, on-screen words in `labels`, pronunciation fixes in `content/pronunciation.json`
  (never in the narration text). One cue = one animation beat (`beat` names it).
- After editing narration: `course-kit scripts`, `course-kit narrate status`, then
  `course-kit narrate generate` for changed cues, then re-render the affected chapters.
- Course text, narration and illustrations are original. Credit sources in `attribution`.

## Language and source material

- `language` in `content/course.json` (`en` or `fr`) is the language of every learner-facing text:
  lesson content, narration, on-screen labels, activity widgets and messages. Code, identifiers,
  file names and these instructions stay in English. The app shell translates itself.
- A course built by `course-kit new` keeps the author's material in `sources/`: `sources/md/`
  holds Markdown conversions, `sources/index.json` lists them and `docs/course_outline.md` maps
  every chapter to the sources it uses. Read the relevant sources before writing a chapter; follow
  the author's notation, examples and order unless the outline says otherwise. Do not copy
  third-party text or figures verbatim; rewrite and credit them in `attribution`.

## Manim rules

- Use `prose(...)` (`Text`) for words and `MathTex` for math; isolate equation parts with
  `named_tex` instead of token indices.
- Wrap each beat in `with self.cue("cNN"):`; the cue lasts as long as its audio. Keep content above
  `CAPTION_SAFE_Y`, clear updaters at the end of their beat, and compute data before animating
  (never fit or simulate per frame).
- Colors: dark background `BG` with the Okabe-Ito accents from `course_kit.video.scene`; give each
  accent one meaning per course and never rely on color alone (add labels, markers or dashes).

## Streamlit rules

- Initialize widget keys with `state.init(key, default)` before creating the widget and do not
  pass `value=` as well; change widget values only in callbacks.
- Estimation runs only after an explicit button press, on training data only. Teacher-only UI is
  gated by `state.teacher_mode()` (a session switch, not access control).

## Before finishing a change

Run `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .`. For media changes,
render the affected chapter as a draft and inspect frames (`course-kit frames`).
