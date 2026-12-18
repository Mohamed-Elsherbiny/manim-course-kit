# Compatibility contract

What existing courses rely on, and how each promise is protected. Changes to anything listed here
must be **additive**: existing course files keep loading with their current meaning, existing
imports and command lines keep working. An unavoidable incompatible change needs a written reason,
a migration plan and the course owners' approval *before* it is implemented.

Reference consumers: the fixture course in `tests/fixture_course/` (always), the template in
`template/` (always) and `sysID_course` (via the downstream check below, when checked out).

## 1. Public Python interfaces

A name listed here may gain optional parameters or fields, but must not be removed, renamed or
change meaning. Protected by `tests/test_compat_contract.py::test_public_names_still_exist` (an
`ast` check, so Manim and torch need not be installed) and
`test_registry_specs_keep_their_fields_and_helpers`.

| Module | Protected names |
|---|---|
| `course_kit` | `__version__` (the installed package version; source: `version` in `pyproject.toml`) |
| `course_kit.content_schema` | `SCHEMA_VERSION`, `SUPPORTED_SCHEMA_VERSIONS`, `DEFAULT_STRATEGY`, `STRATEGIES`, `SOURCES_DIR`, `LEVELS`, `KINDS`, `Field`, `FIELDS`, `fields`, `check_type`, `markdown_table`, `resolve_source`; strategies `Step`, `Strategy`, `STRATEGY_SPECS`, `strategy`, `needed_by`, `strategy_table`, `SHAPES`, `DEFAULT_MASTERY_THRESHOLD`; coding exercises `resolve_exercise_data`, `EXERCISE_DATA_DIR`, `EXERCISE_DATA_LIMIT`, `DEFAULT_PYODIDE_URL` |
| `course_kit.registry` | `ROOT_ENV`, `COURSE_FILE`, `WORDS_PER_SECOND`, `CUE_PAD`, `project_root`, `load_course`, `available_parts`, `parts_if_in_course`, `load_part` (+ `load_part.cache_clear`), `cache_clear`, `CourseSpec` (+ `schema_version`, `pyodide_url`), `PartSpec` (+ `strategy`, `driving_problem`, `project`), `ChapterSpec` (+ `sources`, `prerequisites`, `experiments`, and the strategy fields `explanation`, `inquiry`, `conclusion`, `worked_example`, `practice`, `problem`, `solution`, `milestone`, `mastery`, `exercises`), `NarrationCue` (all fields and helpers: `chapter`, `chapter_ids`, `total_target_s`, `audio_path`, `word_count`, `transcript_text`, `completion_key`) |
| `course_kit.validate` | `validate_course(root)`, `validate_outline(path)`, `course_problems(root)`, `Problem` (`message`, `file`, `part_id`, `chapter_id`, `field`) |
| `course_kit.authoring` | `inspect_project`, `inspect_course`, `list_lessons`, `inspect_lesson`, `list_artifacts`, `validate_project`, `course_root`; results `ProjectInfo`, `EnvironmentHints`, `CourseInfo`, `PartInfo`, `LessonSummary`, `LessonInfo`, `LessonPaths`, `CueInfo`, `SourceInfo`, `ArtifactReport`, `ChapterArtifacts`, `ArtifactStatus`, `ValidationReport`, `Diagnostic`; errors `NotACourseError`, `CourseContentError`; evidence `VERIFIED`, `INFERRED`, `PRESENCE` (see section 4); change proposals `preview_cue_text`, `apply_proposal`, `CueTextProposal`, `ArtifactImpact`, `AppliedProposal`, `ProposalTargetError`, `ProposalRejected`, `StaleProposalError`, `ProposalWriteError`, `BASIS_TEXT`, `BASIS_AUDIO`, `BASIS_TIMING`, `BASIS_RENDER`; field edits `preview_field_edit`, `FieldTarget`, `FieldProposal`, `EDITABLE` (see section 5); builds `plan_build`, `get_build_status`, `BuildPlan`, `BuildAction`, `ChapterBuild`, `BuildStatus` (ADR 0007) |
| `course_kit.scripts_md` | `chapter_script`, `write_scripts` |
| `course_kit.exercises` | `RUNNER`, `check_names`, `data_files`, `run`, `check`, `notebook`, `notebook_text`; results `CheckResult`, `RunResult`, `ExerciseCheck` (ADR 0010) |
| `course_kit.exercises_cli` | `cmd_check`, `cmd_notebooks`, `add_parsers` |
| `course_kit.ui.code_runner` | `code_runner` (the browser code editor component, ADR 0010) |
| `course_kit.narration.tts` | settings (`TTSSettings`), lexicon (`Lexicon`, `PronunciationRule`), segments (`SpeechSegment`, `chapter_segments`, `segment_key`), cache (`AudioCache`, `ensure_cached`), manifests (`MANIFEST_NAME`, `KEY_FORMAT`, `manifest_path`, `load_manifest`, `save_manifest`, `segment_status`, `generate_segments`, `prune_manifest`, `SyncResult`), audio helpers (`read_wav`, `write_wav`, `wav_duration`, `audio_metrics`, `finish_audio`, `trim_silence`, `limit_peaks`, `split_for_synthesis`, `render_segment`, `ChunkAudio`, `SpeechEngine`), `cue_audio_info` |
| `course_kit.narration.kokoro_engine` | `KokoroEngine`, `MODEL_DIR_ENV`, `model_dir`, `shared_model_dir`, `asset_files`, `verify_assets`, `download_assets`, `check_package_versions`, `select_device` |
| `course_kit.video.scene` | `NarratedScene` (`part_id`, `chapter_id`, `cue()`, `record_experiment()`, `record_input()`, `chapter_title()`, `now()`), `prose`, `named_tex`, `staircase`, `curve`, `step_curve`, `markers`, `axes_box`, `legend`, palette `BG FG MUTED PANEL SKY_BLUE ORANGE BLUISH_GREEN REDDISH_PURPLE YELLOW VERMILLION BLUE`, `FONT`, `CAPTION_SAFE_Y` |
| `course_kit.video.package` | `QUALITIES`, `manim_output`, `timing_file`, `probe`, `transcode`, `build_vtt`, `package_chapter`, `extract_frames` |
| `course_kit.ui.app` | `run(render_lab)`, `progress_markdown`, `nav_key`, `media_timing`, `video_seconds`, `OVERVIEW`, `CHECK`, `INSTRUCTOR`, `PROJECT`, `ROLES`, `has_project` |
| `course_kit.ui.steps` | `RENDERERS`, `ICONS`, `visible`, `heading`, `choice_question`, `written_response`, `mastered_key` (chapter steps beyond the default shell, ADR 0009) |
| `course_kit.ui.state` | `init`, `register`, `keep_widget_state`, `clear_prefix`, `teacher_mode` |
| `course_kit.ui.i18n` | `TEXTS`, `LANGUAGES`, `language`, `table`, `t` |
| `course_kit.ui.slides` | `slide_deck`, `player_html`, `render_slides` |
| `course_kit.factory.*` | `agent`: `Agent`, `AgentResult`, `CopilotAgent`, `ScriptedAgent`, `FACTORY_DIR`, `DENIED_TOOLS`, `ProcessAgent`, `CommandAgent`, `make_agent`, `AGENTS`, `split_command`; `pipeline`: `Factory`, `Settings`, `State`, `Media`, `StepFailed`, `default_gate`, `run`, `STATE_FILE`, `OUTLINE_FILE`, `REPORT_FILE`, `STRATEGY_AUTO`, `strategy_guide`, `EXERCISE_MODES`, `exercise_guide`, `duration`, `say`; `ingest`: `ingest`, `find_brief`, `write_digest`, `SourceFile`; `commands`: `scaffold`, `slugify`, `guess_title`, `template_source` |
| `course_kit.cli` | `main(argv)`, `build_parser()` |
| `course_kit.tools` | `list_tools`, `describe_tool`, `invoke_tool`, `load_declarations`, `TOOLS_FILE`; types `Param`, `ToolSpec`, `ToolCatalog`, `ToolResult`, `UnknownToolError`; statuses `OK`, `PROBLEMS`, `INVALID_ARGUMENTS`, `ERROR`; `EFFECTS`, `READ_ONLY` (see section 5) |
| `course_kit.tools_cli` | `cmd_tools_list`, `cmd_tools_describe`, `cmd_tools_run`, `add_parsers` |
| `course_kit.orchestration` | `plan_tools`, `plan_operation`, `check_plan`, `content_basis`, `submit_job`, `job_status`, `job_plan`, `list_jobs`, `active_job`, `read_log`, `cancel_job`, `resume_job`, `wait_job`, `prune_jobs`; types `ExecutionPlan`, `PlanStep`, `Limits`, `Job`, `StepRecord`; `APPROVALS`, `JOBS_DIR`, `LOCK_FILE`, `STUDIO_DIR`; errors `PlanError`, `ApprovalError`, `JobError`; `changes`: `ChangeSet`, `FileChange`, `AppliedChangeSet`, `ChangeSetWriteError`, `collect_changes`, `apply_changeset`, `load_changeset`, `PROTECTED`; `assistant`: `apply_job_changes`, `discard_job_changes`, `job_changeset`, `review_decision` (ADR 0005, 0006) |
| `course_kit.video.inputs` | `INPUTS_FORMAT`, `render_inputs`, `changed_inputs` |
| `course_kit.studio.launch` | `cmd_studio`, `add_parsers`, `studio_command`, `studio_environment`, `COURSES_ENV` (`COURSE_KIT_STUDIO_COURSES`), `EDIT_ENV` (`COURSE_KIT_STUDIO_EDIT`), `DEFAULT_PORT` (8601), `APP` (ADR 0008) |
| `course_kit.media_cli` | `cmd_media_plan`, `cmd_media_update`, `add_parsers` |
| `course_kit.jobs_cli` | `cmd_list`, `cmd_show`, `cmd_log`, `cmd_cancel`, `cmd_resume`, `add_parsers`, `follow` |

Names used by `sysID_course` today: `registry.{load_part, available_parts, project_root, PartSpec}`,
`scripts_md.write_scripts`, `narration.tts`, `ui.app.{run, progress_markdown}`,
`ui.state.{init, register, keep_widget_state, clear_prefix, teacher_mode}` and the
`video.scene` helpers, palette and `NarratedScene` re-exported by `animations/common.py`.

### Import boundaries

- `course_kit.ui.app` never imports `course_kit.narration`, `course_kit.video`, Manim, PyAV,
  torch, Kokoro, misaki, spaCy, Copier or markitdown.
- `course_kit.cli`, `registry`, `scripts_md`, `validate`, `narration.tts` and `video.package` import
  none of Streamlit, Manim, PyAV, torch, Kokoro, misaki, spaCy, Copier or markitdown at import time.
- `course_kit.authoring` imports only the standard library and light engine modules (not NumPy,
  SciPy, Streamlit, `course_kit.ui`, `course_kit.narration` or `course_kit.factory`); artifact and
  validation calls load `narration.tts` (NumPy) when they run.
- `course_kit.tools` follows the same rule (and does not load `course_kit.narrate_cli`); invoking a
  tool loads the engine modules it wraps.
- `course_kit.cli` does not import Streamlit for `course-kit studio` (the launcher is standard library
  only); Streamlit is imported only by `course_kit.ui` and the Studio views.
- `course_kit.orchestration` follows the same rule; the factory, the tool implementations and the
  speech stack are loaded only when a job step runs.
- `course_kit.exercises` imports only the standard library and `content_schema`/`registry`; it
  runs course code only when `run`/`check` are called (never learner code: learners' code runs in
  their browser). `course_kit.ui.code_runner` loads Streamlit's component API only when drawn.

Protected by `test_learner_app_never_loads_the_render_or_speech_stack`,
`test_command_line_and_content_modules_stay_light`, `test_exercise_services_import_only_the_standard_library` and
`test_authoring_services_import_only_the_standard_library_and_light_engine_modules`.

## 2. Command line

Every command line documented in `README.md` and the `cli` docstring must keep parsing and reaching
the same handler. Protected by `test_documented_command_lines_still_parse`.

```
course-kit check | validate | scripts [--part ID]
course-kit exercises check [--part ID] [--chapter ID]
course-kit exercises notebooks [--part ID] [--out DIR] [--solutions]
course-kit narrate setup [--device auto|cpu|cuda]
course-kit narrate status [--part ID] [--chapter ID ...]
course-kit narrate lexicon
course-kit narrate preview [--part ID] [--cues CH/CUE ...] [--speed X] [--device ...]
course-kit narrate generate [--part ID] (--chapter ID ... | --all) [--cue ID ...] [--force] [--dry-run] [--overwrite-recordings]
course-kit render [--part ID] (--chapter ID ... | --all) [--quality draft|final] [--no-package]
course-kit package [--part ID] [--chapter ID ...] [--quality draft|final]
course-kit probe FILE | course-kit frames FILE T1 T2 ...
course-kit new MATERIALS [COURSE_DIR] [--title T] [--lang en|fr] [--parts-hint H] [--strategy S|auto] [--no-open] [common]
course-kit revise ["feedback"] [--file F] [--course DIR] [--no-open] [common]
course-kit build [--course DIR] [--limit N] [--quality draft|final] [--open] [common]
course-kit progress [--course DIR]
course-kit tools list [--json] | tools describe NAME [--json] | tools run NAME [--arg KEY=VALUE ...] [--json] [--approve DIGEST [--detach]]
course-kit jobs list | show ID | log ID [STEP] | cancel ID | resume ID --approve DIGEST [--detach]   [--course DIR]
course-kit media plan [--part ID ...] [--chapter ID ...] [--quality draft|final] [--include-unverified] [--json]
course-kit media update [same options] [--approve DIGEST] [--detach]
course-kit studio [--course DIR ...] [--port 8601] [--edit] [--no-browser]
common: --agent copilot|command --agent-command "PROGRAM ARGS {prompt} ..." --model M --agent-timeout MIN --[no-]media --[no-]narration --[no-]review-frames --max-fix-rounds N --exercises auto|always|never
```

Exit codes: `validate` 0 when content is OK, otherwise 1. `exercises check` 0 when every solution
passes its tests and every starter fails one, otherwise 1. `tools run` exits like the wrapped command
(0, 1), with 2 for rejected arguments or an unknown tool; for a tool that is not read-only it prints the
plan and exits 3, and with `--approve` exits 0 when the job succeeded, else 1. `media plan` exits 0
when everything is up to date, else 1; `media update` follows `tools run`. The course root is `$COURSE_ROOT`, otherwise
the nearest directory at or above the working directory that contains `content/course.json`.

## 3. Content files

The fields below are described once, as data, in `course_kit.content_schema` (`FIELDS`); the
tables are its `markdown_table(level)` output, and `tests/test_content_contract.py` fails when
they drift. `registry` loads the files and `validate` checks them; the schema module does not
replace either. *Required*: `load` = loading fails without it; `validate` = it loads, but
`course-kit validate` reports it; `no` = optional, the default applies when it is absent.
Types: `str`, `int`, `number`, `list[str]`, `object`, `list[object]`, `map[str]`, `map[object]`
(JSON values; `map[...]` = object with string keys).

Loading never rewrites a content file. Unknown keys in `course.json`, `lesson.json`, a chapter,
an activity and a narration file are **ignored** (forward-compatible). Narration **segments**
accept only `cue`, `beat` and `text`: any other key fails loading, which catches misspelled
properties (protected by `test_narration_segments_still_reject_unknown_keys`). Protected by
`test_minimal_legacy_content_loads_with_documented_defaults` (also checks every declared default
against the registry), `test_complete_fixture_course_validates_cleanly` and the registry and
validation tests.

#### course: `content/course.json`

| Field | Type | Required | Default when absent | Notes |
|---|---|---|---|---|
| `course_id` | str | load | — |  |
| `title` | str | load | — |  |
| `parts` | map[str] | load | — | ordered: part id -> sidebar label; not empty |
| `page_title` | str | no | see notes | default: the value of `title` |
| `page_icon` | str | no | `":material/school:"` |  |
| `language` | str | no | `"en"` | `en` or `fr` |
| `attribution` | str | no | `""` |  |
| `data_note` | str | no | `""` |  |
| `runtime_modules` | list[str] | no | `[]` |  |
| `narration_preview` | object | no | `{}` | `{part, cues: ["CHAPTER/cue"]}` |
| `schema_version` | int | no | `1` | supported: 1 |
| `pyodide_url` | str | no | `"https://cdn.jsdelivr.net/pyodide/v314.0.8/full/"` | base URL of the Pyodide distribution that runs coding exercises in the browser (a local copy works offline) |

#### Schema version

`schema_version` versions the **content contract**, not the software: the course-kit package
version (`course_kit.__version__`, read from the installed metadata, whose only source is
`version` in `pyproject.toml`) changes with every release, the schema version only when the
meaning of content files changes. A document without `schema_version` is version 1, the contract
that existed before the field (all existing courses). Supported: 1.
`validate` reports a non-integer value and a version this course-kit does not support (a newer
one: "upgrade course-kit"). Loading itself does not reject the field. Courses are never migrated
or rewritten automatically; a migration tool is deferred until an incompatible schema change exists.
New courses from the template declare `"schema_version": 1`.

#### part: `content/<part>/lesson.json`

| Field | Type | Required | Default when absent | Notes |
|---|---|---|---|---|
| `part_id` | str | load | — |  |
| `title` | str | load | — |  |
| `short_title` | str | load | — |  |
| `teaching_sequence` | list[str] | load | — |  |
| `chapters` | list[object] | load | — |  |
| `activities` | map[object] | load | — | activity id -> activity; ids equal the chapters' activity ids |
| `media_edition` | str | no | `""` |  |
| `learning_outcomes` | list[str] | validate | `[]` |  |
| `glossary` | map[str] | validate | `{}` |  |
| `next_preview` | str | validate | `""` |  |
| `knowledge_check` | object | validate | `{}` | `{questions, closing_prompt}` with two `___` |
| `strategy` | str | no | `"pwer"` | supported: `pwer`, `poe`, `inquiry`, `worked_examples`, `problem_based`, `project_based`, `mastery` |
| `driving_problem` | object | strategy | `{}` | `{scenario, question, model_answer}`; required by `problem_based` |
| `project` | object | strategy | `{}` | `{title, brief, deliverable, rubric: [{criterion, description}] (at least 1)}`; required by `project_based` |

`strategy` names the part's pedagogical strategy: the ordered steps of its chapter pages and the
fields they need (`content_schema.STRATEGY_SPECS`, ADR 0009). An omitted strategy *is* `"pwer"`
(Predict → Watch → Explore → Reflect): the loaded part is equal either way, so the app behaves
identically. `teaching_sequence` keeps its meaning. Any other value is reported by `validate`; the
app then shows the `pwer` steps.

| `strategy` | Name | Chapter steps (optional in brackets) | Required fields |
|---|---|---|---|
| `pwer` | Predict → Watch → Explore → Reflect | predict → watch → explore → [code] → reflect | `prediction`, `reflection` |
| `poe` | Predict → Observe → Explain | predict → observe → test → [code] → explain → [reflect] | `prediction`, `explanation` |
| `inquiry` | Inquiry-based learning | ask → investigate → [code] → compare → conclude → [reflect] | `inquiry`, `prediction`, `conclusion` |
| `worked_examples` | Worked examples, then independent practice | watch → study → practice → apply → [code] → [reflect] | `worked_example`, `practice` |
| `problem_based` | Problem-based learning | problem → learn → investigate → [code] → solve → [reflect] | `problem`, `solution`, part `driving_problem` |
| `project_based` | Project-based learning | watch → explore → [code] → milestone → [reflect] | `milestone`, part `project` |
| `mastery` | Mastery learning | [predict] → watch → explore → [code] → master | `mastery` · chapters gated by mastery |

Required `"strategy"` fields (the `Required` column of the chapter and part tables): the
strategies named in the notes need them, and `validate` reports each missing one at field level
("chapter S01 needs 'explanation' for strategy poe (...)"); when present, they are checked
whatever the strategy. `prediction` and `reflection` keep their old rule for `pwer` (and unknown
strategies): loading fails without them. For the other strategies they load as `{}` when absent.
Optional steps appear only when the chapter has their field. Strategy fields are new trailing
dataclass fields with empty defaults (`ChapterSpec`, `PartSpec`, `LessonInfo`, `PartInfo`), so
existing specs are equal and existing scripts are byte-identical (the readable script gains a
section only for a field that is set). Inspection's `defaulted` lists do not include them.
`SCHEMA_VERSION` stays 1: a course using a new strategy needs a course-kit that supports it (older
engines report the strategy as unsupported).

#### chapter: each entry of `chapters` in lesson.json

| Field | Type | Required | Default when absent | Notes |
|---|---|---|---|---|
| `id` | str | load | — |  |
| `title` | str | load | — |  |
| `scene_class` | str | load | — |  |
| `objective` | str | load | — |  |
| `activity_id` | str | load | — |  |
| `target_duration_s` | number | load | — |  |
| `prediction` | object | strategy | — | `{question, options, feedback}`; required by `pwer` (loading fails without it), `poe`, `inquiry` |
| `reflection` | object | strategy | — | `{question, options, correct, explanation}`; required by `pwer` (loading fails without it); optional step elsewhere |
| `sources` | list[str] | no | `[]` | paths under `sources/`, relative to the course root |
| `prerequisites` | list[str] | no | `[]` | ids of earlier chapters of the course |
| `experiments` | list[str] | no | `[]` | opaque, course-defined experiment keys |
| `explanation` | object | strategy | `{}` | `{prompt, model_answer, criteria?}`; required by `poe` |
| `inquiry` | object | strategy | `{}` | `{question, evidence_prompt?}`; required by `inquiry` |
| `conclusion` | object | strategy | `{}` | `{prompt, model_answer, criteria?}`; required by `inquiry` |
| `worked_example` | object | strategy | `{}` | `{problem, steps: [{title?, work, why?}] (at least 2), answer}`; required by `worked_examples` |
| `practice` | list[object] | strategy | `[]` | list of `{question, options, correct, explanation, hint?}` (at least 1); required by `worked_examples` |
| `problem` | object | strategy | `{}` | `{statement, prompts?}`; required by `problem_based` |
| `solution` | object | strategy | `{}` | `{prompt, model_answer, criteria?}`; required by `problem_based` |
| `milestone` | object | strategy | `{}` | `{task, checklist (at least 1), deliverable?}`; required by `project_based` |
| `mastery` | object | strategy | `{}` | `{threshold? (0 < t ≤ 1, default 0.8), questions: [{question, options, correct, explanation, hint?}] (at least 2), remediation}`; required by `mastery` |
| `exercises` | list[object] | strategy | `[]` | list of `{id, title, prompt, starter, solution, tests, hints?, data?, packages?}` (at least 1); required by no strategy: the optional `code` step of every strategy shows them |

Optional chapter metadata (none of it changes scripts, captions, cue keys or the app):

- `sources`: files or folders the chapter is based on, relative to the course root and inside
  `sources/` (the convention of `docs/course_outline.json`, for example `sources/md/notes.md.md`;
  `/` or `\` separators). `course_kit.content_schema.resolve_source(root, ref)` resolves one and
  rejects absolute paths, drive letters, UNC paths, `..`, `:` and links or junctions that leave
  `sources/`; it never reads the file. `validate` reports unsafe and missing entries. Consumers: the
  factory (the chapter prompt asks the agent to record them; the revise prompt lists the recorded
  sources of built chapters, unsafe paths left out), and later Course Studio's source view and
  source-grounded review.
- `prerequisites`: ids of chapters that must come **earlier** in the course (course.json part
  order, then chapter order). Chapter ids are unique across the course, so references cross parts.
  `validate` reports unknown ids, self-references, duplicates and later chapters; ordering also
  rules out cycles. Consumers: later structural checks and Studio's curriculum view.
- `experiments`: the course's own experiment keys (for example the `"<id>|<role>"` keys that scenes
  record with `record_experiment`). course-kit treats them as opaque strings: it checks only that
  they form a list of distinct non-empty strings, and the timing-file fingerprints are unchanged.
  Consumers: later dependency tracking (which videos and activities to re-check when an experiment
  changes), artifact inspection and Studio.

Coding exercises (`exercises`, ADR 0010): an optional chapter field for every strategy; when set,
the chapter page shows a **Code it** step after its activity. Learners edit `starter` in a code
editor and run it in their browser with Pyodide (`pyodide_url` in `course.json`); Check runs the
`test_*` functions of `tests` after their code. `validate` checks the shape, parses (never runs)
`starter`, `solution` and `tests`, requires a `test_` function, unique ids, and `data` files that
exist under `data/` (`resolve_exercise_data`, same path rules as `sources`), at most
`EXERCISE_DATA_LIMIT` bytes per exercise. `course-kit exercises check` runs solutions and starters
in the course environment. The readable script lists the exercises only when they are set.

Exposed as `CourseSpec.schema_version`, `PartSpec.strategy` and `ChapterSpec.sources`,
`.prerequisites`, `.experiments` (tuples). These are new trailing dataclass fields with immutable
defaults, so positional and keyword construction, attribute access and equality of legacy specs are
unchanged. `dataclasses.asdict` of a spec now also lists these keys; nothing in course-kit or
sysID_course serializes specs.

#### activity: each value of `activities` in lesson.json

| Field | Type | Required | Default when absent | Notes |
|---|---|---|---|---|
| `title` | str | validate | — |  |
| `try_this` | list[str] | validate | — |  |
| `teacher_notes` | str | validate | — |  |

#### narration: `content/<part>/narration/<chapter>.json`

| Field | Type | Required | Default when absent | Notes |
|---|---|---|---|---|
| `chapter_id` | str | load | — | equals the file's chapter id |
| `segments` | list[object] | load | — | cues `c01`, `c02`, ... in order |
| `equations` | list[str] | no | `[]` |  |
| `labels` | list[str] | no | `[]` |  |

#### segment: each entry of `segments` in a narration file (no other keys are accepted)

| Field | Type | Required | Default when absent | Notes |
|---|---|---|---|---|
| `cue` | str | load | — |  |
| `beat` | str | load | — |  |
| `text` | str | load | — | plain speakable prose, no markup or equations |

#### tools: `content/tools.json` (optional: course-declared tools; no other keys are accepted)

| Field | Type | Required | Default when absent | Notes |
|---|---|---|---|---|
| `format` | int | validate | — | 1 |
| `tools` | list[object] | validate | — | tool declarations |

#### tool: each entry of `tools` in content/tools.json (no other keys are accepted)

| Field | Type | Required | Default when absent | Notes |
|---|---|---|---|---|
| `name` | str | validate | — | `course_[a-z0-9_]{1,40}`; unique in the file |
| `uses` | str | validate | — | a declarable engine tool (`validate`, `narration_status`) |
| `title` | str | no | see notes | default: the engine tool's title |
| `summary` | str | no | see notes | default: the engine tool's summary |
| `arguments` | object | no | `{}` | fixed arguments of the engine tool; callers cannot override them |
| `implementation` | object | no | see notes | reserved: course code (`kind: python`) from Phase 4 |

`content/tools.json` is optional (course-declared tools, section 5). When the file exists,
`validate` also reports its problems; when it is absent, nothing changes.

Further rules checked by `validate`: activity ids equal the chapters' `activity_id`s and are unique
across parts; chapter ids are unique across the course; `scene_class` is defined in
`animations/<part>.py`; predictions have `question`, ≥2 `options` and `feedback`; reflections and
knowledge-check questions have a valid `correct` index and an `explanation`; `closing_prompt` has
exactly two `___`; cues are `c01, c02, …`; narration text is speakable (none of
`\ ^ _ { } $ = < > | * # [ ]`); `language` is `en` or `fr`.

The app depends on: `completion_key` = `"<part>:<chapter>:complete"`; session keys `nav_part`,
`nav_page_<part>`, `course_role`, `pred_<chapter>`, `refl_<chapter>`, `kc_<part>_q<i>`,
`kc_<part>_submitted`; and activity state cleared by the `<activity id lower>_` prefix on chapter reset.
Coding exercises keep `step_<chapter>_code_<exercise id>_{code,attempts,score,total,passed,event}` and
`code_gen_<chapter>` (bumped by a chapter reset); the editor's unsaved text lives in the browser tab's
`sessionStorage`.

#### Other content files

`content/narration_tts.json` (engine, model, voice, speech, audio and g2p settings; the keys
`description`/`notes` are documentation and do not affect cache keys) and
`content/pronunciation.json` (`rules`, cue-specific `cues`). `docs/course_outline.json` is validated
when present: parts `part01, part02, …`, chapters with unique ids, a title and an `activity_id`,
and `sources` as a list of paths.

## 4. Media and build files

| File | Contract |
|---|---|
| `assets/video/<part>/<chapter>.mp4` | H.264, yuv420p, AAC when narrated, `moov` before `mdat`; draft 854×480@15, final 1920×1080@30 |
| `assets/captions/<part>/<chapter>.vtt` | WebVTT built by `build_vtt(timing["cues"])`: ≤48 characters per line, ≤2 lines per block, timed by word share |
| `assets/captions/<part>/<chapter>_timing.json` | keys `chapter_id part_id scene_class duration narrated audio_sources pixel_width pixel_height frame_rate experiments cues quality`; each cue `cue beat start end text audio audio_source audio_duration_s`; `experiments` maps `"<id>\|<role>"` → fingerprint; optional `inputs` `{format: 1, engine, files: {path: sha256}}` (render inputs, ADR 0007; absent in files rendered before it) |
| `assets/audio/<part>/<chapter>_<cue>.wav` | cue audio; WAVs absent from the manifest are instructor recordings, never overwritten by default |
| `assets/audio/<part>/narration_manifest.json` | `{"format": 1, "engine", "segments": {"<chapter>_<cue>": {file, key, beat, display_text, spoken_text, duration_s, model, voice, speed, settings_fingerprint, device, phonemes, generated_at}}}` |
| `build/timings/<480p15\|1080p30>/<chapter>.json` | written by `NarratedScene.tear_down`, read by the packager |
| `build/tts_cache/` | keyed by spoken text + every generation setting (`KEY_FORMAT = 1`) |
| `build/studio/jobs/<job_id>/` | jobs of approved plans (ADR 0005): `plan.json` (the approved plan with its digest), `job.json` (`format: 1`, `status` queued/running/succeeded/failed/cancelled/stale, `steps` with status, exit code, log, message, result; worker PID; content basis), `steps/<step>.log`, `worker.log`, `cancel`, and for agent operations `workspace.json`, `changeset.json`, `review.json`; `build/studio/active.lock` while a writing job runs. Created only by an explicit submit |
| `build/studio/services/learner.json`, `learner.log` | the course app started from Studio (PID, port, URL); created only by "Start the learner app" |
| `notebooks/<part>/<chapter>[_solutions].ipynb` | written only by `course-kit exercises notebooks` (nbformat 4; data files embedded); the app builds the same notebook in memory for its download button |
| `build/factory/state.json` | `{"version": 1, "steps": {id: {status, attempts, seconds, premium_requests, updated, …}}, "config", "revisions"}`; step ids `environment`, `outline`, `spec:<part>`, `chapter:<part>:<ch>`, `media:…`, `review:…`, `wrapup:<part>` |

Changing the cache-key algorithm, `build_vtt` or `chapter_script` output would make every existing
course's committed scripts, captions or audio look stale. The downstream check (section 6) compares
them byte for byte. In course-kit they are protected by
`test_scene_audio_status_tracks_generated_recorded_missing_and_stale_cues`,
`test_app_reads_packaged_media_for_learners_and_teachers`, `test_captions_follow_cue_timing_and_keep_every_word`,
`test_cache_key_covers_text_and_generation_settings_but_not_documentation` and
`test_only_changed_segments_are_regenerated`.

### Artifact status (`course_kit.authoring.list_artifacts`)

Read-only: nothing is rendered, synthesized, decoded or written. Each `ArtifactStatus` has a
`status` and the `evidence` it rests on: `verified` (compared with what the engine derives from the
current content), `inferred` (derived from another verified artifact) or `presence` (only the
file's existence is known).

| Artifact | Status: criterion (evidence) |
|---|---|
| script `<chapter>_script.md` | `current`/`stale`: the text equals `chapter_script(chapter)` (verified); `missing` (presence) |
| timing `<chapter>_timing.json` | `invalid`: not a JSON object, or lacks `chapter_id part_id scene_class duration narrated audio_sources cues` (verified); `stale`: its `chapter_id`, `part_id` or `scene_class` differs, its cue ids or texts differ from the narration, a cue's `audio` flag or `audio_duration_s` (±1.5 ms) no longer matches the cue WAV, or a recorded render input changed (verified); otherwise `current`; `missing` (presence) |
| captions `<chapter>.vtt` | `stale`: differs from `build_vtt(timing cues)` (verified); `stale`: equal, but the timing file is stale (inferred); `current`: equal and the timing file current (verified); `present`: the timing file is missing, unreadable or incomplete (presence); `missing` |
| video `<chapter>.mp4` | `stale`: its timing file is stale (inferred); `current`: its timing file is current and records render inputs, all unchanged (inferred); `present`: otherwise, freshness unknown (presence); `missing` |
| cue audio `<chapter>_<cue>.wav` | `tts.segment_status`: `current`/`stale` by the manifest key of the current spoken text and settings (verified; the WAV bytes are not hashed); `recording`: not in the manifest (presence; not compared with the text); `invalid`: the narration settings, the narration text or the manifest cannot be used (presence); `missing` |

Not verifiable from the files: whether a video rendered before render inputs were recorded matches the current scene code, data files a scene read without `record_input`, whether
the timing file's `experiments` fingerprints match the data, and whether a recording matches its
text. `ChapterArtifacts.quality` is the timing file's `quality` (`draft`/`final`) as recorded.

## 5. Behavior

- Lesson shell: overview → chapters (*Predict → Watch → Explore → Reflect*) → knowledge check;
  teacher mode adds silent slides, key equations, teacher notes and the instructor guide; learner
  mode hides them. App-shell texts exist in `en` and `fr` with identical keys and placeholders.
- The app never renders, encodes or synthesizes; a missing video shows the render command.
- Coding exercises run in the learner's browser (a Web Worker with Pyodide); the server never runs
  learner code. The session keeps the code and the check summary; the solution appears after the
  first check (at once in teacher mode); progress summary and instructor guide list the exercises.
- Factory: each finished step is skipped on a re-run; failed checks go back to the agent at most
  `max_fix_rounds` times; every passed step is a Git commit; the agent may not push or rewrite history.

Covered by `test_kit_app.py`, `test_kit_media.py`, `test_kit_narration.py` and `test_factory.py`.

### Change proposals (`course_kit.authoring`, ADR 0003)

Two operations: replace the text of one narration cue, and edit one field of `course.json` or
`lesson.json` (`preview_field_edit`, the fields in `EDITABLE`, including the part's `strategy`,
`driving_problem`, `project` and the chapter strategy fields; same rules, with script impacts
only, see the ADR 0003 amendment; switching `strategy` is blocked while a field it needs is
missing). The rules for cue text:

- `preview_cue_text(root, chapter_id, cue, text)` writes nothing and neither uses nor fills the
  registry caches. The chapter id must name exactly one chapter and the cue id exactly one segment,
  and the narration file (links resolved) must lie inside the course root; otherwise
  `ProposalTargetError` is raised. A replacement that is not a string returns an invalid proposal
  (a diagnostic, no diff, no impacts); non-string ids or a missing root raise `TypeError`. The `CueTextProposal` holds
  the target, the unified diff, the new file content, the diagnostics and the impacts:
  - `introduced`: problems only the edited course has (they block), plus an empty or unchanged
    text, or a chapter that validation could not check;
  - `resolved` and `preexisting`: for information;
  - `impacts`: one `ArtifactImpact` per artifact of the chapter, with its status now and the status
    `list_artifacts` will report right after apply, and a `basis`: `text`, `audio`, `timing` or
    `render`;
  - `follow_up` commands in the order they must run (never run here): `course-kit scripts`, then
    `course-kit narrate generate ... --cue` (a scene refuses stale cue audio), then
    `course-kit render ... --quality <recorded quality>` (which also re-packages the video and
    captions); and `digest`.
- `apply_proposal(root, proposal, *, approve)`: `approve` must equal `proposal.digest`, which
  approves exactly one file change (base hash → new content). Apply recomputes everything from fresh
  reads. It raises before writing for another root, a stale or ambiguous target
  (`StaleProposalError`), a digest mismatch, or an invalid edit (`ProposalRejected`), and raises
  `ProposalWriteError` (`written=False`) if the replacement fails. After the replacement it never
  raises and returns `AppliedProposal(written=True, verified, problems, previous_content, impacts,
  impacts_changed, artifacts, artifacts_error)`.
- Only the bytes of the cue's JSON string value change (new text as UTF-8); formatting, line
  endings and every other key and value are preserved. The guarantee is atomic file replacement
  (temporary file in the same folder, then `os.replace`) with a last-minute staleness check; there
  is no lock. The registry caches are cleared after the replacement.

Protected by `tests/test_proposals.py`.

### Educational tool registry (`course_kit.tools`, ADR 0004)

- `list_tools(root=None)` returns the engine tools and, with a root, the tools the course declares in
  `content/tools.json`, plus the diagnostics of invalid declarations. `describe_tool(name, root=None)`
  returns one `ToolSpec` (name, title, summary, parameters, `effects`, `requires`, `cli`, `invocable`,
  and `json_schema()` for the arguments).
- `invoke_tool(root, name, arguments)` takes an explicit course root (never `$COURSE_ROOT` or the
  working folder) and raises only for misuse (`TypeError`) and unknown names (`UnknownToolError`).
  Arguments are validated before anything runs: unknown keys, types, fixed choices, and part and
  chapter ids read from the course. The `ToolResult` has `status` (`ok`, `problems`,
  `invalid_arguments` with exit code 2, `error`), `exit_code`, JSON-serializable `data`,
  `diagnostics`, and `lines`.
- Parity: for the same course and arguments, `lines` and `exit_code` equal what the equivalent
  command prints and returns (`validate` ↔ `course-kit validate`; `narration_status` ↔
  `course-kit narrate status`, including its default part, the first one). When the command
  crashes (unspeakable narration in `narrate status`), the tool returns `error` with the lines
  printed before the crash and exit code 1.
- Only tools whose `effects` are exactly `("read",)` are invoked in this version: `validate` and
  `narration_status`. Every other command is described with its effects (`write:content`,
  `write:docs`, `write:build`, `write:artifacts`, `subprocess`, `render`, `synthesize`, `network`,
  `agent`, `git`) and `invocable=False`; invoking it returns `error` and runs nothing.
- Course-declared tools (`content/tools.json`, the tables in section 3): each declaration binds a
  declarable engine tool (`uses`) with fixed `arguments` that callers cannot override; names
  start with `course_`, so they never shadow an engine tool. A declaration never runs course code;
  an `implementation` of kind `python` is reserved and rejected until Phase 4. Invalid
  declarations are left out and reported, and every declaration of a duplicated name is left out.

Protected by `tests/test_tools.py`.

### Distribution name

From 0.2.0 the engine is published on PyPI as `manim-course-kit`. The import package
(`course_kit`), the `course-kit` command and the Copier template stay the same. A course's
`pyproject.toml` names the dependency `manim-course-kit` (in `dependencies`, the `render`/`narration`
groups and `[tool.uv.sources]`). uv rejects a path or Git source whose name differs from the
package, so a course created earlier has to rename its `course-kit` entries. `__version__` and
`inspect_project` still accept the old name.

## 6. Downstream check (cross-repository regression gate)

```powershell
cd path\to\course-kit
uv run python scripts/check_downstream.py ..\sysID_course                  # contracts + the course's pytest and ruff
uv run python scripts/check_downstream.py ..\sysID_course --contracts-only # contracts only (about 1 min)
uv run python scripts/check_downstream.py ..\sysID_course --candidate D:\worktrees\course-kit-feature
```

The script never edits the course. It:

1. **verifies the engine identity**: the course environment must import `course_kit` from the
   candidate checkout. If the course's editable dependency points elsewhere, the candidate is layered
   for that run only (`uv run --with-editable`);
2. runs the **engine contracts** on the course's real files: `validate` is clean, every committed
   `*_script.md` equals `chapter_script`, every `.vtt` equals `build_vtt` of its timing file, timing
   cues equal the narration cues, and no synthesized cue is stale. These are the comparisons of
   `course_kit.authoring.artifacts` (shared with `list_artifacts`); the gate fails only on these
   engine-contract conditions, not on the additional timing freshness evidence;
3. runs the course's own `pytest`, `ruff check` and `ruff format --check`;
4. fails if the run changed the course. Every `uv` call uses `--frozen`. Before and after, it
   records the Git status, the SHA-256 of every file that is already modified or untracked (Git
   status cannot see further edits to those), the SHA-256 of `uv.lock`, and the size and
   modification time of ignored files under `assets/` (videos and cue audio are not hashed).
   Pre-existing user changes are preserved and protected. Nothing is excluded: tool caches such
   as `.venv/`, `build/` and `.pytest_cache/` are ignored by Git, and ignored files are tracked
   only under `assets/`. Protected by `test_downstream_snapshot_sees_edits_that_git_status_cannot`.

Normal engine tests never need the sibling repository, a Copilot login or a renderer.

## 7. Change policy

1. Additive changes only; new content fields are optional and validated only when present.
2. Update `README.md`, the Copier template and this document in the same change.
3. Before a change is called complete: `uv run pytest`, `ruff check` and `ruff format --check` in
   course-kit, then `scripts/check_downstream.py` against every available course.
4. Never weaken an assertion here to make a change pass. Never repoint a course's dependency
   configuration without its owner's approval.

## Frozen v1 entry points

The v1 baseline is [tests/v1-contract.txt](../tests/v1-contract.txt). It extends the existing public name and legacy invocation tests. Each command line records the command path or an argument's name, arity, required flag and parser action. Schema entries preserve the field type, presence rule and default. Python entries preserve parameter positions, names, calling conventions and whether an argument is mandatory. Keyword-only callback fields can be added with defaults. The classroom, storyboard, scientific and UI entry points in this baseline are supported for v1. Internal Studio state and unlisted test utilities remain private.

Keep additions backward compatible. For an incompatible replacement, introduce an opt-in alternative first, retain the previous spelling through the v1 series, issue a deprecation warning with a migration example and schedule removal for a major version after owner review. Keep reading implicit schema 1 manifests from 0.3. Follow [manifest migration and rollback](release.md#upgrade-and-rollback) and [database recovery](streamlit-cloud.md#verify-a-guest-revision-and-rehearse-recovery). Never change an applied migration in place.
