# Architecture baseline (Phase 0)

Snapshot of `course-kit` and its first consumer `sysID_course` before Course Studio work begins.
Recorded on 2026-12-07. The source code and tests remain the authority; this document describes them.

## Revisions and environments

| | course-kit | sysID_course |
|---|---|---|
| Commit | `05e77f2` (2026-12-03), branch `main`, clean | `70a4c53` (2026-12-03), branch `main`, 2 commits ahead of `origin/main` |
| Untracked user files at baseline | none | `docs/ai_agent_context.md`, `docs/COURSE_STUDIO_ROADMAP.md` (the master specification); untouched |
| Package version | `0.2.0` in `pyproject.toml`; `course_kit.__version__` still says `0.1.0` | `0.1.0` |
| Python / uv | CPython 3.12.12, uv 0.10.7 | same |
| Engine resolution | own checkout | `course-kit = { path = "../course-kit", editable = true }`; the venv imports `<course-kit checkout>\src\course_kit` (verified) |
| Key packages | numpy 2.5.5, scipy 1.18.1, streamlit 1.68.0, copier 9.19.1, markitdown 0.1.10, pytest 9.2.0, ruff 0.17.6 (Manim, PyAV and torch not installed: dev group only) | numpy 2.5.5, scipy 1.18.1, streamlit 1.67.0, plotly 7.2.0, pandas 3.1.2, manim 0.22.1, av 19.0.2, kokoro 0.9.4, misaki 0.9.4, torch 2.11.0+cu128, pytest 9.2.0, ruff 0.17.6 |
| System tools | MiKTeX `latex` and `dvisvgm` on `PATH` | same |

## Baseline check results (executed, before any Phase 0 change)

| Repository | Command | Result |
|---|---|---|
| course-kit | `uv sync --frozen` | no changes |
| course-kit | `uv run pytest` | **36 passed**, 0 failed, 0 skipped (157 s) |
| course-kit | `uv run ruff check .` / `ruff format --check .` | all passed / 42 files formatted |
| sysID_course | `uv sync --all-groups --frozen` | re-registered the editable course-kit only |
| sysID_course | `uv run pytest` | **173 passed**, 0 failed, 0 skipped (205 s) |
| sysID_course | `uv run ruff check .` / `ruff format --check .` | all passed / 100 files formatted |

Warnings: only Streamlit's benign "missing ScriptRunContext" log lines when `ui` code runs outside
`streamlit run`. No known failing test in either repository.

Engine outputs reproduced exactly from sysID's existing artifacts (current engine, read-only):
27/27 `*_script.md` files byte-identical to `chapter_script`; 27/27 `.vtt` files byte-identical to
`build_vtt` of their timing files; 185/185 cue audio files `current`; `validate_course` reports
nothing.

Media available in sysID_course: 27 MP4 videos, 27 WebVTT + 27 timing files, 185 cue WAVs and
3 narration manifests (parts 1 to 3, nine chapters each). MP4 and WAV files are local only (not
committed); captions, timings and manifests are committed. No Manim render or speech synthesis
was run in Phase 0.

## course-kit package structure

```
src/course_kit/
  __init__.py          version and the lazy-import policy
  cli.py               argparse entry point `course-kit` (wires the *_cli modules and factory.commands)
  registry.py          course root discovery, CourseSpec / PartSpec / ChapterSpec / NarrationCue, lru caches
  validate.py          `course-kit validate`: deterministic content checks + docs/course_outline.json schema
  scripts_md.py        readable narration scripts (<chapter>_script.md)
  check_cli.py         `course-kit check`: environment report
  narrate_cli.py       `course-kit narrate setup|status|lexicon|preview|generate`
  render_cli.py        `course-kit render|package|probe|frames` (Manim through `python -m manim` subprocess)
  narration/tts.py     settings, pronunciation lexicon, segments, cache keys, manifests, audio levelling (NumPy only)
  narration/kokoro_engine.py   Kokoro-82M model download/verification and synthesis (torch, lazy)
  video/scene.py       NarratedScene (cue-timed beats, timing JSON), drawing helpers, palette (Manim)
  video/package.py     PyAV transcode, WebVTT, probe, frame extraction (PyAV imported lazily)
  ui/app.py            the lesson shell (`run(render_lab)`), knowledge check, progress, instructor guide
  ui/state.py          Session State helpers shared with course activities
  ui/i18n.py           every app-shell string in en and fr
  ui/slides.py + slide_player.html   teacher slides from the packaged video and cue timings
  ui/steps.py          chapter steps beyond the default shell (strategies, ADR 0009; Code it, ADR 0010)
  ui/code_runner/      browser code editor: Streamlit component running Pyodide in a Web Worker
  exercises.py + exercises_cli.py   coding exercises: shared test runner, CPython check, notebooks
  factory/ingest.py    author material → sources/md (markitdown, Office COM, notebooks, CSV, ZIP)
  factory/agent.py     Agent protocol, CopilotAgent (headless `copilot -p`), ScriptedAgent (tests)
  factory/pipeline.py  resumable Factory: steps, gate (validate/ruff/pytest), Media, Git commits, report
  factory/commands.py  `course-kit new|revise|build|progress`, Copier scaffolding, opening the app
  factory/prompts/*.md prompt templates (string.Template)
template/ + copier.yml       Copier template for new courses (instructions, skills, example part)
tests/                       fixture course (domain-free) + tests
```

Optional stacks are imported only where needed: Streamlit in `ui/`, Manim in `video/scene.py`,
PyAV inside `video/package.py` functions, torch/Kokoro in `narration/kokoro_engine.py`, Copier and
markitdown inside `factory/` functions. The extras are `render`, `narration` and `factory`.

## Data flow

```
content/*.json ──registry──► CourseSpec / PartSpec / ChapterSpec ──► ui.app (learner/teacher shell)
      │                               │                      └─► course render_lab(activity_id)
      │                               ├─► scripts_md ─► content/<part>/narration/*_script.md
      │                               ├─► narration.tts ─► build/tts_cache ─► assets/audio + manifest
      │                               └─► video.scene (NarratedScene in animations/<part>.py)
      │                                       └─► build/media + build/timings ─► video.package
      │                                               └─► assets/video/*.mp4, assets/captions/*.vtt + *_timing.json
      └─► validate (content contract) ◄── factory gate (validate, ruff, pytest after every agent step)
```

The course supplies the numerical core (`src/<pkg>/core`, no Streamlit/Manim/course-kit imports),
per-part glue (`course/partNN.py`), activities (`ui/`), scenes (`animations/`), data scripts and
content. Scenes record dataset fingerprints (`record_experiment`) in the timing JSON; the course's
own tests check that the app can reach the same experiments.

## Build pipeline (today)

Manual: edit content → `course-kit scripts` → `course-kit narrate status/generate` → `course-kit
render --part P --chapter C` (draft/final) → packaging → `course-kit probe/frames` → course tests.
Staleness is tracked in only two places: narration cache keys (per cue) and the timing JSON
produced by renders. There is no dependency graph between content, datasets, scenes and videos;
`Factory.revise` re-renders chapters whose `animations/<part>.py` or narration file changed in Git.

## Agent integration

`course-kit new|revise|build` drive the GitHub Copilot CLI headless (`copilot -p`, `--allow-all-tools`
with denied `git push|reset|rebase|clean|checkout|restore|remote|filter-branch`), one step at a
time, in the course folder. Prompts go to `build/factory/prompts/`, transcripts and usage to
`build/factory/logs|usage/`, state to `build/factory/state.json`. After each step the gate runs
`course-kit validate`, `ruff` and `pytest`; failures return to the agent up to `max_fix_rounds`.
Every passed step is committed. Tests use `ScriptedAgent` and a fake `Media`; Copilot is never called.

## Test inventory

| course-kit file | Covers |
|---|---|
| `test_kit_registry.py` | loading, media paths, mismatch errors, root discovery, readable scripts |
| `test_kit_app.py` | AppTest: overview, chapter page, activity hook, knowledge check, teacher mode, French shell, i18n parity, slide player |
| `test_kit_media.py` | WebVTT timing and wrapping, slide deck, narration preview cues |
| `test_kit_narration.py` | lexicon, segments, cache keys, incremental generation, recordings, chunking, levelling, model dir |
| `test_factory.py` | ingestion, scaffolding in en/fr (template validates), validate/outline problems, pipeline steps, resume, fixes, limits, revise, Copilot agent process handling |
| `test_compat_contract.py` (Phase 0) | public names, spec fields, 22 documented command lines, legacy minimal content, clean validation, scene audio status, packaged media in the app, downstream contract check, import boundaries |

sysID_course: `test_core.py`, `test_part02_core.py`, `test_part03_core.py` (numerical core),
`test_app*.py` (AppTest per part), `test_content_media.py` (registry structure, datasets vs
generators, packaged media vs reachable experiments), `test_narration.py` (pronunciation, import
boundary).

## Known limitations and risks at baseline

1. **sysID `uv.lock` lags engine metadata.** course-kit `812e466` added the `xls` extra to
   markitdown; sysID's lock still records the older list. A plain `uv run`/`uv sync` in sysID
   rewrites `uv.lock` (observed once during this baseline and reverted by hand). Use `--frozen`, or
   let the course owner commit a refreshed lock. Any engine metadata change repeats this.
2. `course_kit.__version__` (`0.1.0`) disagrees with `pyproject.toml` (`0.2.0`).
3. Narration segments cannot carry extra keys: `NarrationCue(**segment)` raises `TypeError`. All
   other content levels ignore unknown keys.
4. Global state: `project_root()` depends on `$COURSE_ROOT` or the working directory, and
   `render_cli`, `video.package`, `NarratedScene` and `narration.tts.TTSSettings.load()` call it
   implicitly. Loading is cached per root string (`lru_cache`). A multi-course authoring service
   must pass roots explicitly and manage the caches.
5. `validate` finds scene classes by regular expression in `animations/<part>.py` (no import); it
   does not check timing, media or dataset consistency (the course tests do).
6. The timing JSON has no format version (the narration manifest has `format: 1`, the factory
   state `version: 1`).
7. Manim scene code (`video/scene.py`) and PyAV packaging are not executed by course-kit tests (the
   dev environment does not install Manim); only names and pure helpers are checked. Render
   smoke tests require a course environment with the `render` group and LaTeX.
8. The factory agent runs with every tool allowed except the denied Git commands. This is not a
   sandbox (relevant to Phase 4).
9. Test durations: about 2.5 min for course-kit (Copier scaffolding, AppTest, Git) and 3.5 min for
   sysID_course.
