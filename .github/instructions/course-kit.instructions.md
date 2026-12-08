---
applyTo: "**"
description: "Rules for the shared course engine (course-kit), its Copier template and the course factory."
---
# course-kit (shared engine, template and factory)

- Keep it domain-free: no imports from any course package, no subject-specific wording, colors or
  data. Course-specific text belongs in `content/course.json`, behavior in hooks passed by the
  course (for example `run(render_lab)`).
- Keep optional stacks lazy: `registry`, `content_schema`, `scripts_md` and `narration.tts` need only the standard
  library, NumPy and SciPy; Streamlit only in `ui/` and `studio/` (not `studio/launch.py`), Manim only in `video/scene.py`, PyAV only
  inside functions of `video/package.py`, torch/Kokoro only in `narration/kokoro_engine.py`,
  Copier and markitdown only inside `factory/` functions (extra `factory`).
- Coding exercises (ADR 0010): learner code runs only in the learner's browser (Pyodide in
  `ui/code_runner/`, a static component without a build step); the server never executes it.
  `exercises.py` is standard library on import and runs only course content (solutions and
  starters) when `check`/`run` are called; `validate` parses exercise code, never runs it.
- `authoring/` is framework-independent: standard-library imports only (`narration.tts` inside
  functions), an explicit course root at every entry point (never `$COURSE_ROOT` or the working
  folder), fresh reads, no subprocesses. Inspection, artifact and validation services are read-only;
  the only writer is `apply_proposal`, for an approved proposal (ADR 0003; cue text and the
  `EDITABLE` fields). It reuses the engine's
  checks instead of copying them; `scripts/check_downstream.py` shares its comparisons.
- `tools/` (the educational tool registry) follows the same rules: standard library on import, an
  explicit root, and only tools whose effects are exactly `read` are invocable (ADR 0004). A wrapped
  command keeps byte parity: its output is pinned by a test before it is refactored, and the tool's
  `lines`/`exit_code` equal the command's. Course-declared tools (`content/tools.json`) only bind
  engine tools; course code is not run before Phase 4.
- `orchestration/` (plans, jobs, worker, agent worktrees, change sets) is standard library on import
  with an explicit root. Anything that writes, renders, synthesizes, downloads or calls an agent runs
  only from an approved plan (`ExecutionPlan.digest`) in the job worker, as an argument vector (never
  a shell string) in the course's own environment (ADR 0005). Agents edit a Git worktree outside the
  course; the course changes only when a reviewed change set is applied (ADR 0006). Nothing in
  `orchestration/` runs on import or when a job is only listed or read. Never describe it as a sandbox.
- The content schema (`course.json`, `lesson.json`, narration JSON), the CLI and the media paths
  are a contract with every course: change them backward-compatibly, and update `README.md` and
  the Copier template (`template/`, `copier.yml`) in the same change.
- `studio/` (Course Studio) reads through the authoring services with explicit roots, never imports
  course code, writes nothing on open or rerun, and shows write controls only with `--edit` and the
  per-course toggle; every write is a previewed proposal, change set or job approved by its digest
  (ADR 0008). It listens on localhost only.
- Every learner-facing string of the app shell lives in `ui/i18n.py` with the same keys for every
  language.
- Pedagogical strategies are data (`content_schema.STRATEGY_SPECS`, ADR 0009): a part's
  `strategy` lists the chapter steps; renderers live in `ui/app.py` (the four `pwer` steps) and
  `ui/steps.py` (the others), prompt guides in `factory/prompts/strategies/<id>.md`. Keep `pwer`
  byte-identical (rendering, scripts, progress summary, guide); strategy fields are optional, with
  empty defaults, and `validate` requires them per strategy. Learner answers stay in the session.
- Test every behavior on the fixture course in `tests/` (no dependency on any real course); the
  factory is tested with a fake agent, never by calling Copilot.
