# Development status

## Phase 0: Baseline and regression protection

**Status: Verified, reviewed and approved.** Local commit `92d91b0` ("Phase 0: baseline,
compatibility contract and downstream regression gate"); not pushed.

### Objective

Understand the current implementation, record its baseline behavior, inventory the interfaces that
existing courses depend on, and add the smallest regression protection that catches engine
changes affecting them, including against the real `sysID_course`.

### Implemented

- `docs/ARCHITECTURE_BASELINE.md`: revisions, environments, structure, data flow, build pipeline,
  agent integration, test inventory, executed baseline results and known limitations.
- `docs/COMPATIBILITY_CONTRACT.md`: protected Python names, import boundaries, CLI lines, content
  schemas (required, optional and defaults), media/build file formats, behavior, the downstream
  gate and the change policy, each mapped to the tests that protect it.
- `docs/COURSE_STUDIO_ROADMAP.md`: phases, statuses and the rules that apply to every phase.
- `docs/adr/0001-downstream-regression-gate.md`: why the gate is a read-only script with a
  candidate overlay.
- `tests/test_compat_contract.py` (46 tests, fixture course only, no network, renderer or Copilot):
  - public names of 16 modules (checked with `ast`, so Manim and torch are not needed) and the
    fields and helpers of the registry specs;
  - 22 documented command lines parse and reach the same handler;
  - minimal legacy content (only the required fields, plus unknown future keys) loads with the
    documented defaults;
  - the complete fixture course validates cleanly (`course-kit validate` exit 0);
  - `cue_audio_info` reports current, missing, recording and stale audio as the renderer expects;
  - the app reads packaged media (narrated caption for learners, slides for teachers);
  - the downstream contract check accepts consistent media and flags script and caption drift;
  - import boundaries: the learner app loads no speech or render stack, and the CLI and content
    modules load no Streamlit or heavy stacks.
- `scripts/check_downstream.py`: the cross-repository gate (engine identity, engine contracts on
  real artifacts, the course's pytest and ruff, no changes to the course).
- `README.md`: the downstream check and the new documents in "Developing course-kit".

No engine source file under `src/` was changed, and nothing in `sysID_course` was changed.

### Files changed

| Repository | File | Change |
|---|---|---|
| course-kit | `README.md` | added the downstream-check section |
| course-kit | `docs/ARCHITECTURE_BASELINE.md`, `docs/COMPATIBILITY_CONTRACT.md`, `docs/COURSE_STUDIO_ROADMAP.md`, `docs/DEVELOPMENT_STATUS.md`, `docs/adr/0001-downstream-regression-gate.md` | new |
| course-kit | `tests/test_compat_contract.py` | new |
| course-kit | `scripts/check_downstream.py` | new (repository tooling, not packaged) |
| sysID_course | none | `uv.lock` was rewritten once by a plain `uv run` during the baseline (see the limitations); that line was reverted by hand and the file is identical to `HEAD` |

Committed after review as `92d91b0`.

### Architectural decisions

- The Phase 0 documents live in course-kit, because the engine owns the platform roadmap and
  `sysID_course` is a protected consumer.
- The downstream gate is a script, not an engine module or a pytest test that needs the sibling
  repository (ADR 0001).
- All downstream `uv` calls use `--frozen`, and the gate fails if the course's Git status or lock changes.

### Public interfaces added or modified

None in the `course_kit` package. New tooling: `scripts/check_downstream.py`.

### Backward-compatibility impact

None: no engine code changed. The new tests pin existing behavior.

### Test results (executed)

| Run | course-kit | sysID_course |
|---|---|---|
| Baseline (before changes) | pytest **36 passed** (157 s); ruff check and format clean | pytest **173 passed** (205 s); ruff check and format clean |
| After Phase 0 | pytest **82 passed** (36 existing + 46 new), 2 warnings (60 s); ruff check and format clean | through `check_downstream.py`, engine identity verified (`course-kit\src\course_kit`): contracts 27 chapters, 27/27 scripts and 27/27 caption files identical, 185/185 cues current, validate clean; pytest **173 passed** (68 s); ruff check and format clean; Git status and `uv.lock` unchanged |

The 2 warnings are Copier's `DirtyLocalWarning` in the two scaffolding tests: the template
source (this checkout) has the uncommitted Phase 0 files. They disappear once those are committed.

Candidate-overlay checks (contracts only, temporary copies of course-kit outside both repositories):

- a pristine copy was layered with `--with-editable`, verified as the imported engine, and passed;
- a copy with a deliberate regression (caption `MAX_LINE` 48 → 40) failed on every caption file.

Not run in Phase 0: Manim renders, Kokoro synthesis, packaging with PyAV and live Copilot steps.

### Known limitations

See `ARCHITECTURE_BASELINE.md`, "Known limitations and risks at baseline". The ones that matter
most for the next phases:

1. sysID's `uv.lock` lags course-kit metadata, so a plain `uv run`/`uv sync` in sysID rewrites it.
   The course owner should either commit a refreshed lock or keep using `--frozen`. This needs a decision.
2. Narration segments reject unknown keys, which blocks optional per-cue metadata.
3. Implicit course root and per-process caches limit multi-course services (Phase 2).
4. `course_kit.__version__` disagrees with `pyproject.toml`.
5. The timing JSON has no format version.

### Remaining risks

- The byte-identity checks treat any intended change in script or caption output as drift. That is
  deliberate, but it means such a change must come with regenerated course files.
- The overlay installs an ephemeral environment (about 15 s, cached by uv) and relies on uv's
  `--with` layering taking precedence. The gate verifies this on every run rather than assuming it.
- Media pipelines (render, packaging, synthesis) are protected only by unit-level tests and the
  existing-artifact comparisons, not by end-to-end runs.

### Recommended next phase: Phase 1 proposal (as reviewed)

Goal: make the content contract explicit and extensible without changing any existing file or meaning.

1. **One declarative description of the content schema** in a small standard-library module
   (for example `course_kit/content_schema.py`): fields, required/optional, defaults and level
   (course, part, chapter, activity, narration, segment). `registry` keeps its loading code;
   `validate` and a generated section of `COMPATIBILITY_CONTRACT.md` use the description; a test
   keeps the document and the code in sync.
2. **Forward compatibility for narration segments**: accept unknown segment keys (keep them in an
   optional mapping instead of raising). This is additive; existing files are unaffected.
3. **Optional metadata, each with a concrete consumer**:
   - chapter `sources` (paths under `sources/`, already in `course_outline.json`): Studio's
     source view and the factory's revise prompts. Validated: paths exist.
   - chapter `prerequisites` (chapter ids): structural checks (Phase 7) and the curriculum view.
     Validated: references exist and point to earlier chapters.
   - chapter `experiments` (opaque course-defined keys such as `"P1-FO-TRAIN|train"`): dependency
     tracking (Phase 5) and Studio. Validated: the type only, because the meaning is course-specific.
   - part-level `strategy`, defaulting to the current *Predict → Watch → Explore → Reflect* shell
     (`"pwer"`), with `teaching_sequence` unchanged. Only the default is implemented; other values
     are rejected until a shell supports them.
   - optional `schema_version` in `course.json`. Absent means the current (legacy) contract.
   No other new fields (concepts, difficulty, assessment references) without a consumer.
4. Expose these through `PartSpec`/`ChapterSpec` as new optional fields with defaults, so existing
   attribute access and dataclass construction keep working.
5. **Acceptance**: the existing and compatibility tests pass unchanged; new tests cover each
   optional field present and absent and each invalid case; the template gains nothing mandatory;
   `check_downstream.py ..\sysID_course` passes with byte-identical scripts and captions and no
   change to sysID files.

Open questions for the reviewer: refresh sysID's `uv.lock` or keep `--frozen`? Fix
`__version__` now or in Phase 1? Keep this file and the docs in course-kit while the master
specification stays in `sysID_course/docs/`?

Review decisions: keep `--frozen` (a lock refresh is a separate maintenance operation); fix the
version in Phase 1 as an isolated change; course-kit `docs/` is authoritative and the master
specification in sysID_course is a historical reference. Narration segments keep rejecting
unknown keys (proposal item 2 withdrawn).

---

## Phase 1: Stabilize and extend content contracts

**Status: Verified, awaiting review.** Do not start Phase 2 before this phase is reviewed.
Not committed (the version fix is isolated in `src/course_kit/__init__.py` and its test, so it can be
committed separately).

### Objective

Make the content contract explicit and extensible for future authoring services and Course Studio
without changing any existing file, behavior or output.

### Implemented

- **Version source (maintenance).** `course_kit.__version__` comes from the installed metadata
  (`importlib.metadata.version("course-kit")`), whose only source is the static `version` in
  `pyproject.toml` (hatchling). Editable installs carry the same metadata. A source tree that was
  never installed reports `0+unknown`. No bump, no new dependency. It is now `0.2.0`, matching
  `pyproject.toml`.
- **`course_kit.content_schema`** (new, standard library only). It describes every field of every
  content level as data: type, `load`/`validate`/optional, default and notes. It also defines schema
  versions (`SCHEMA_VERSION = 1`, `SUPPORTED_SCHEMA_VERSIONS`), strategies (`pwer`), `check_type`,
  `markdown_table` and `resolve_source`. It is not a schema interpreter: `registry` keeps its loading
  code and `validate` its checks. Tests keep the module, the registry defaults and the contract
  document in sync.
- **Optional metadata** (registry fields with immutable defaults; checked by `validate` when present):
  - `course.json` `schema_version`: an integer, default 1. Non-integers, unsupported and newer
    versions are reported ("upgrade course-kit"). No migration and no rewrite of existing content.
  - lesson.json `strategy`: default `pwer`. An explicit `pwer` gives an equal `PartSpec`, so the app
    behaves identically. Other values are reported. The app, labels and `teaching_sequence` are unchanged.
  - chapter `sources`: paths under `sources/`, relative to the course root, as in
    `course_outline.json`. `resolve_source` rejects absolute paths, drive letters (including
    `C:rel`), UNC paths, `..`, `:` and links or junctions that leave `sources/`. It never reads files.
    Missing files are reported with a fix hint.
  - chapter `prerequisites`: course-wide chapter ids (ids are already unique across parts). Unknown,
    self, duplicate and later chapters are reported; the ordering rule also excludes cycles.
  - chapter `experiments`: opaque course keys, checked only as a list of distinct non-empty strings.
    The fingerprint mechanism is unchanged.
- **Consumer of `sources`.** The factory chapter prompt asks the agent to record the chapter's
  sources. The revise prompt lists the recorded sources of built chapters and leaves out unsafe paths.
- **Narration segments** still reject unknown keys (now documented as a protection and tested).
- **Downstream gate.** In addition to Git status, the snapshot holds SHA-256 hashes of files that were
  already modified or untracked, `uv.lock`, and the size and mtime of ignored media under
  `assets/` (videos and WAVs are not hashed). It reports exactly which file changed. This also
  fixed `-z` handling in the Git queries found by the new test.
- **Template:** `"schema_version": 1` in `course.json`; the instructions and the author-narration
  skill mention the optional chapter fields. Nothing new is mandatory.

### Files changed (course-kit only; sysID_course untouched)

| File | Change |
|---|---|
| `src/course_kit/__init__.py` | version from installed metadata |
| `src/course_kit/content_schema.py` | new |
| `src/course_kit/registry.py` | `CourseSpec.schema_version`, `PartSpec.strategy`, `ChapterSpec.sources/prerequisites/experiments` |
| `src/course_kit/validate.py` | checks for the optional metadata |
| `src/course_kit/factory/pipeline.py`, `factory/prompts/chapter.md`, `factory/prompts/revise.md` | record and list chapter sources |
| `scripts/check_downstream.py` | content snapshot |
| `template/content/course.json.jinja`, `template/.github/copilot-instructions.md`, `template/.github/skills/author-narration/SKILL.md` | schema version, optional field guidance |
| `tests/test_content_contract.py` | new (21 tests) |
| `tests/test_compat_contract.py` | +3 tests (49 now): version, `content_schema` names, snapshot detection; legacy-defaults test also checks every declared default |
| `tests/test_factory.py` | revise prompt lists recorded sources |
| `README.md`, `docs/COMPATIBILITY_CONTRACT.md`, `docs/COURSE_STUDIO_ROADMAP.md`, `docs/DEVELOPMENT_STATUS.md`, `.github/instructions/course-kit.instructions.md` | documentation |

### Public interface additions

`course_kit.content_schema` (see the contract); `CourseSpec.schema_version`, `PartSpec.strategy`,
`ChapterSpec.sources`, `.prerequisites` and `.experiments`. No removal or rename.
`dataclasses.asdict` of a spec now lists the new keys; nothing serializes specs.

### Test results (executed)

| Check | Result |
|---|---|
| Targeted (`test_content_contract.py`, `test_compat_contract.py`, two factory tests) | 72 passed |
| course-kit `pytest` | **107 passed**, 2 warnings (Copier `DirtyLocalWarning`: uncommitted template files) |
| course-kit `ruff check` / `ruff format --check` | clean / 51 files formatted |
| Downstream, direct (`check_downstream.py ..\sysID_course`) | engine `course-kit\src\course_kit` verified; 27/27 scripts and 27/27 captions byte-identical; audio current 185/185; validate clean; sysID pytest **173 passed**; ruff clean; no change (2 untracked files hashed, 212 ignored media files tracked) → PASSED |
| Downstream, isolated overlay, full suite (temporary copy of the working tree, `--candidate`) | the candidate copy verified as the imported engine; same contract results; sysID pytest **173 passed**; ruff clean; no change → PASSED |
| sysID_course Git status after all runs | only the user's two untracked docs; `uv.lock` identical |

### Known limitations

- Loading accepts an unsupported `schema_version` or `strategy` (only `validate` reports them). The
  app shows the PWER shell regardless.
- `resolve_source` checks paths, not the content type; a source may be a file or a folder.
- `experiments` are not checked against what the scenes record (the meaning is course-specific;
  there is no course hook yet).
- The overlay's ephemeral environment takes about 15 s to build the first time.

### Remaining risks

- A future change to `markdown_table` formatting requires regenerating the contract tables (the
  test says so).
- Courses that already use keys named `sources`, `prerequisites`, `experiments` or `strategy` with
  another meaning would now get validation reports. None exist in the fixture, template or sysID_course.

### Recommended next phase: Phase 2 proposal (for review)

Read-only authoring services first, in a new `course_kit/authoring/` package (standard library
only, no Streamlit), reusing `registry`, `validate`, `narration.tts` and `scripts_md`:

1. `inspect_project(path)`: course root, schema version, language, parts, environment hints, and
   whether the course is a Git repository.
2. `inspect_course(path)` / `list_lessons(path)` / `inspect_lesson(path, chapter_id)`: typed,
   frozen result dataclasses built from `CourseSpec`/`PartSpec`/`ChapterSpec`, including the
   Phase 1 metadata and `resolve_source` results.
3. `list_artifacts(path)`: per chapter, the script, captions, timing, video and cue audio, with a
   status (current / stale / missing / recording) from the existing manifests and the same
   comparisons as the downstream contract check (moved into a shared function so the script
   reuses it).
4. `validate_project(path)`: structured diagnostics (level, file, field, message) wrapping
   `validate_course` without changing its output.
5. An explicit `root` everywhere: no `$COURSE_ROOT` or working-folder dependence, cache-safe with
   several courses in one process.
6. Acceptance: the same services inspect the fixture course and sysID_course (read-only, through
   the downstream gate) with identical code; opening a project changes no file; no write
   operations until reviewed.

---

## Phase 2: Programmatic authoring API

**Status: Verified** (read-only services and the first validated change proposal; awaiting review).
All required gates passed after the close-out: course-kit pytest and Ruff, and the full downstream
gate for sysID_course, kalman_course and demo_course (section "Phase 2 close-out" below). The
demo_course gate had been blocked by a stale dependency path; it was repointed with the owner's
authorization. Additional proposal types are deferred (not part of this phase's scope as closed).
Nothing is committed. Phase 2 was started on request while Phase 1 still awaits review; it builds
on the uncommitted Phase 1 work and lists its own changes separately below.

### Milestone: read-only services

**Status: verified, awaiting review.** Design: ADR 0002.

#### Phase 1 handoff review (before any change)

- The Phase 1 working-tree diff matches the handoff: the same 17 modified and 2 untracked files,
  the public additions (`content_schema`, `schema_version`, `strategy`, `sources`, `prerequisites`,
  `experiments`, version from metadata) and the template notes. No discrepancy found.
- Before any change, the Phase 1 working-tree files were copied with SHA-256 hashes so that the
  Phase 2 changes could be diffed on their own.
- Baseline (Phase 1 code): course-kit pytest **107 passed** (2 Copier `DirtyLocalWarning`); ruff
  clean, 51 files formatted. Gate `--contracts-only`: sysID_course 27 chapters, 27/27 scripts and
  27/27 captions identical, audio current 185, PASSED; kalman_course 3/3, 3/3, current 21, PASSED;
  demo_course FAILED before any check (see limitations).
- Git status at the start:

  | Repository | HEAD | Working tree |
  |---|---|---|
  | course-kit | `92d91b0` | Phase 1: 17 modified, 2 untracked |
  | sysID_course | `70a4c53` (ahead 2) | untracked `docs/COURSE_STUDIO_ROADMAP.md`, `docs/ai_agent_context.md` (user files) |
  | kalman_course | `23b6307` | clean |
  | demo_course | `47d67b4` | clean |

#### Implemented: read-only milestone

`course_kit.authoring` is a new package. It imports only the standard library and light engine
modules; `narration.tts` (NumPy) is loaded inside the artifact and validation calls. It does not
use Streamlit or any other UI framework. Each entry point takes an explicit root, reads fresh,
writes nothing and starts no subprocess (ADR 0002).

| Function | Returns |
|---|---|
| `inspect_project(root)` | `ProjectInfo`: root, course id, title, language, schema version, parts, `git_root` (nearest folder with `.git`), `EnvironmentHints` (pyproject, lock, `.venv`, `animations/`, `sources/`, outline, the course's `[tool.uv.sources] course-kit` and whether its path exists), engine version |
| `inspect_course(root)` | `CourseInfo`: every course.json field (defaults applied) and `defaulted` (optional fields absent from the file); `PartInfo` per part with `strategy`, sequence, outcomes, chapter/activity ids, `defaulted`, or `error` when the part cannot load |
| `list_lessons(root)` | `LessonSummary` per lesson (= chapter) in course order: position, index in part, scene class, activity, target duration, cues, words |
| `inspect_lesson(root, chapter_id)` | `LessonInfo`: the summary plus objective, questions, cues, equations, labels, `sources` resolved with `resolve_source` (`SourceInfo`: path, exists, problem), `prerequisites`, `experiments`, `defaulted`, completion key and `LessonPaths` |
| `list_artifacts(root)` | `ArtifactReport` of `ChapterArtifacts` (script, timing, captions, video, per-cue audio, recorded quality); `counts()` by kind and status |
| `validate_project(root)` | `ValidationReport` of `Diagnostic` (severity `error`, message, file, part, chapter, field); `lines()` is exactly what `course-kit validate` prints |

Errors: `NotACourseError` when the root has no `content/course.json`, and `TypeError` for a missing
root. `CourseContentError` (with `.file`) is raised when `list_lessons`, `inspect_lesson` or
`list_artifacts` needs a part that cannot load. `inspect_course` lists such a part with its `error`,
and `validate_project` reports it.

Supporting changes:

- `registry`: private uncached readers `_read_course` and `_read_part`. The cached loaders call them,
  so cached behavior is unchanged.
- `validate`: `Problem` and `course_problems(root)`. Each existing message is tagged where it is
  emitted, and `validate_course` returns the messages. The output is identical to Phase 1 on 9
  deliberately broken fixture variants (1 to 21 problems each: course, lesson, narration, unloadable
  part, settings, lexicon, outline, unloadable course.json, missing scenes) and on the 3 real
  courses (checked by importing the saved Phase 1 module).
- `scripts/check_downstream.py`: `contract_problems` uses the shared comparisons of
  `authoring.artifacts`. It fails on the same conditions with the same messages and summary. An
  unreadable timing file, unusable narration settings or unspeakable narration are now reported;
  before, they made the inner run crash, which also failed the gate.

#### Artifact status criteria

Each status records its evidence: `verified` (compared with what the engine derives from the
current content), `inferred` (derived from another verified artifact) or `presence` (existence only).

| Artifact | Criterion |
|---|---|
| script | `current`/`stale`: equals `chapter_script` (verified); `missing` |
| timing | `invalid`: not a JSON object or lacks the 7 required keys (verified); `stale`: chapter/part/scene class differ, cue ids or texts differ from the narration, or a cue's `audio` flag or `audio_duration_s` (±1.5 ms) no longer matches its WAV (verified); `current`; `missing` |
| captions | `stale`: differs from `build_vtt(timing cues)` (verified), or equal but the timing is stale (inferred); `current` (verified); `present`: no readable or complete timing file (presence); `missing` |
| video | `stale`: its timing file is stale (inferred); otherwise `present` (presence: never decoded or compared with scene code); `missing` |
| cue audio | `current`/`stale`: manifest key vs. current spoken text and settings (verified through the manifest; WAV bytes not hashed); `recording` (presence); `invalid`: settings, narration text or manifest unusable; `missing` |

The full table is in `COMPATIBILITY_CONTRACT.md` section 4.

#### Files changed in the read-only milestone (course-kit only; no downstream file changed)

| File | Change |
|---|---|
| `src/course_kit/authoring/__init__.py`, `model.py`, `project.py`, `artifacts.py`, `validation.py` | new |
| `src/course_kit/registry.py` | `_read_course`, `_read_part` (uncached readers behind the cached loaders) |
| `src/course_kit/validate.py` | `Problem`, `course_problems`; `validate_course` delegates; `_chapter_metadata` split into `_sources` + `_id_list` (private) |
| `scripts/check_downstream.py` | shared comparisons; docstring |
| `tests/test_authoring.py` | new (7 tests) |
| `tests/test_compat_contract.py` | public names of `course_kit.authoring` and `validate.Problem/course_problems`; authoring import boundary (+1 test) |
| `docs/adr/0002-read-only-authoring-api.md` | new |
| `docs/COMPATIBILITY_CONTRACT.md`, `docs/COURSE_STUDIO_ROADMAP.md`, `docs/DEVELOPMENT_STATUS.md`, `README.md`, `.github/instructions/course-kit.instructions.md` | documentation |

The Copier template is unchanged: the course-facing content, CLI and media contract did not change.

#### Public interface additions

`course_kit.authoring` (above); `course_kit.validate.Problem` and `course_problems`. No removal,
rename or change of meaning; `validate_course` and `course-kit validate` output are unchanged.

#### Test results (executed)

| Check | Result |
|---|---|
| course-kit `pytest` | **116 passed** (107 + 7 authoring + 1 import boundary + 1 public-names parameter), 2 Copier `DirtyLocalWarning` (uncommitted template files) |
| course-kit `ruff check` / `ruff format --check` | clean / 58 files formatted |
| Validate equivalence (saved Phase 1 module vs. Phase 2) | identical on 12 of 12 cases |
| Inspection, one process, working folder outside every repository (the session folder), `COURSE_ROOT` set to a missing folder | all six calls on sysID_course, kalman_course and demo_course; no file changed in any course (gate snapshots before and after, run twice) |
| sysID_course vs. Phase 1 | scripts 27/27 current, captions 27/27 current, cue audio 185 current (same as Phase 1); new evidence: timing 27/27 current, videos 27/27 present (quality `final`); validate clean |
| kalman_course | scripts 3/3, timing 3/3, captions 3/3 current, videos 3 present (`draft`), audio 21 current; validate clean |
| demo_course | scripts 1/1, timing 1/1, captions 1/1 current, video present (`draft`), audio 4 current; validate clean; `engine_path_exists` false (see limitations) |
| Gate, full (`check_downstream.py` on the three courses, all `uv` calls `--frozen`) | sysID_course: engine verified, same contract line as the baseline, pytest **173 passed**, ruff clean, no change → PASSED. kalman_course: same contract line as the baseline, pytest **48 passed**, ruff clean, no change → PASSED. demo_course: FAILED, pre-existing (below) |
| Git status after all runs | course-kit: Phase 1 files plus the 7 new Phase 2 files; sysID_course, kalman_course and demo_course identical to the start |

#### Known limitations

- **demo_course cannot be gated.** Its `pyproject.toml` points `course-kit` to
  `../sysID_course/packages/course_kit`, which no longer exists, so `uv run --frozen` cannot build
  its environment, even with the candidate layered on top. This predates Phase 2 (same failure in the
  baseline). It was left unchanged (repointing a course's dependency needs its owner's approval).
  The read-only API still inspects it from course-kit's environment and flags the broken path
  (`EnvironmentHints.engine_path_exists`).
- Artifact evidence limits: videos are never decoded, so a video is at best `present`. It is `stale`
  only through its timing file, and edits to scene code, datasets or `experiments` fingerprints are
  invisible. Instructor recordings are not compared with their text. Synthesized audio is checked
  through the manifest key, not by hashing the WAV. Files left over from removed chapters or cues
  are not listed.
- `validate_project` keeps `course-kit validate`'s side effect of clearing and refilling the
  registry caches. The other services neither use nor fill them.
- The gate now requires a candidate that contains `course_kit.authoring` (ADR 0002).
- `CourseInfo.schema_version` and `PartInfo.strategy` are reported as written, even when
  unsupported. `validate_project` reports them.

### Milestone: validated change proposals (replace the text of a narration cue)

**Status: verified in the Phase 2 close-out, awaiting review.** Design: ADR 0003 (and an amendment to ADR
0002: `apply_proposal` is the only writer in `course_kit.authoring`).

#### Before editing

- The saved read-only diff (16 files) was reviewed against the read-only section above. Git status
  was unchanged since the end of that milestone. All 26 modified or untracked course-kit files were
  copied with SHA-256 hashes, so this milestone has its own diff.
- Git status at the start: course-kit `92d91b0` with Phase 1 and the read-only milestone uncommitted;
  sysID_course `70a4c53` (2 untracked user docs); kalman_course `23b6307` and demo_course `47d67b4` clean.

#### API

```python
from course_kit.authoring import apply_proposal, preview_cue_text

proposal = preview_cue_text(root, "S01", "c01", "New text for the opening cue.")  # writes nothing
proposal.diff  # unified diff of content/part01/narration/S01.json (one line)
proposal.introduced, proposal.resolved, proposal.preexisting  # Diagnostic tuples
proposal.impacts  # ArtifactImpact per artifact of S01: before -> after, evidence, basis, action
proposal.follow_up  # commands to run afterwards, in the engine's order (never run here)
# A reviewer reads the above and decides; approval names the reviewed proposal's digest.
if reviewer_approved:  # only possible when proposal.valid
    result = apply_proposal(root, proposal, approve=proposal.digest)
    result.written, result.verified, result.artifacts  # True, True, ChapterArtifacts after the edit
```

- Preview resolves the target, builds the edited file in memory, validates the whole course twice
  (as it is and with the edit) with the existing checks, and predicts the artifact statuses. It
  neither writes files nor uses the registry caches.
- The digest approves exactly one file change: this file with its current hash replaced by this new
  content, for this root, chapter, cue and old and new text. Apply recomputes the target, the edit,
  the validation and the impacts from fresh reads, and the approval must equal both the proposal's
  digest and the one recomputed now. Diff, diagnostics and impacts are a review aid; apply returns
  the recomputed impacts with `impacts_changed`, which does not block.
- Targets: the chapter id must name exactly one chapter (in every readable `lesson.json`) and the
  cue id exactly one segment of the raw narration JSON. The narration file, with links resolved,
  must lie inside the course root, and parts whose `lesson.json` resolves outside the root are not
  searched. Otherwise `ProposalTargetError` is raised.
- Blocking: only problems introduced by the edit (multiset difference), an empty or unchanged text,
  or a chapter that validation could not check (its part or the narration settings cannot load).
  Pre-existing problems elsewhere do not block.
- Write outcome:
  - every rejection happens before the replacement (`ProposalRejected`, `StaleProposalError`);
  - a failing replacement raises `ProposalWriteError` with `written=False`;
  - after the replacement nothing is raised: `AppliedProposal(written=True, verified, problems,
    previous_content, artifacts from the chapter-level helper, artifacts_error)`.
- Guarantee: atomic file replacement (temporary file in the same folder, flush and fsync, then
  `os.replace`) with a last-minute staleness check, and no lock. Only the bytes of the JSON string
  value change; new text is written as UTF-8. The registry caches are cleared after the replacement.

#### Artifact impacts a reviewer sees

Real preview of replacing `S01` cue `c01` in sysID_course (not applied):

| Artifact | Now | After apply | Basis | Meaning |
|---|---|---|---|---|
| script `S01_script.md` | current (verified) | stale (verified) | text | the script generated from the new narration differs |
| timing `S01_timing.json` | current (verified) | stale (verified) | text | the rendered cue text no longer matches; new cue times only after a re-render with the new audio |
| captions `S01.vtt` | current (verified) | stale (inferred) | timing | built from the stale timing; new captions depend on the re-rendered timing |
| video `S01.mp4` | present (presence) | stale (inferred) | render | packaged with the stale timing; a current video exists only after a re-render |
| audio `S01_c01.wav` | current (verified) | stale (verified) | text | new spoken text, new audio key; the new duration is known only after synthesis |
| audio of the other cues | current (verified) | current (verified) | text | unchanged |

Follow-up shown (not run), in the order the engine requires (see "Phase 2 close-out" below):
`course-kit scripts --part part01`, `course-kit narrate generate --part part01 --chapter S01 --cue
c01`, `course-kit render --part part01 --chapter S01 --quality final`. For an
instructor recording the basis is `audio`: it stays `recording`, and the reviewer is told that its
match with the new text cannot be checked. When the cue is a `narration_preview` cue (kalman_course
and demo_course), a note says so. The edit affects no other chapter.

#### Files changed in this milestone (course-kit only; no downstream file changed)

| File | Change |
|---|---|
| `src/course_kit/authoring/proposals.py`, `src/course_kit/authoring/_jsonspan.py` | new |
| `src/course_kit/authoring/model.py` | proposal types and errors, impact bases |
| `src/course_kit/authoring/__init__.py` | exports, docstring |
| `src/course_kit/registry.py` | `_read_part(..., texts=None)`: private in-memory overlay |
| `src/course_kit/validate.py` | body moved into `_course_checks(root, read_course, read_part)`; `course_problems` unchanged in behavior |
| `tests/test_proposals.py` | new (10 tests, 11 cases) |
| `tests/test_compat_contract.py` | public names of the proposal API |
| `docs/adr/0003-validated-change-proposals.md` | new |
| `docs/adr/0002-read-only-authoring-api.md` | status amended |
| `docs/COMPATIBILITY_CONTRACT.md`, `docs/COURSE_STUDIO_ROADMAP.md`, `docs/DEVELOPMENT_STATUS.md`, `README.md`, `.github/instructions/course-kit.instructions.md` | documentation |

Template: unchanged (no course-facing contract change).

#### Verification (executed)

| Check | Result |
|---|---|
| Validate equivalence (saved read-only-milestone `validate.py` vs. now) | identical on 12 of 12 cases (9 broken fixture variants, 3 real courses) |
| course-kit `pytest` | **127 passed** (116 + 11 new proposal tests, counting both line-ending variants), 2 Copier `DirtyLocalWarning` |
| course-kit `ruff check` / `ruff format --check` | clean / clean |
| Proposal tests (fixture copies in temporary folders only) | valid edit with impacts; invalid edits (markup, with the exact `validate` message; empty; unchanged; non-string); pre-existing problems and an unrelated broken part do not block, and the chapter-level report still works where `list_artifacts` fails; a broken target part blocks; unknown chapter or cue; duplicate cue; chapter id in two parts; chapter id and part id resolving outside the root (outside files unchanged); wrong approval, tampered text or hash, foreign root, intervening edit, cue made ambiguous after preview; a concurrent write right before the replacement (detected, no temporary file left); byte-exact apply with LF and CRLF, unknown keys and non-ASCII text, statuses equal to the prediction, caches refreshed; impacts recomputed after an audio change; replacement failure (`written=False`, original intact), report failure and verification failure after the write (`written=True`) |
| Preview-only on the three courses from outside the repositories, `COURSE_ROOT` set to a missing folder | sysID_course, kalman_course and demo_course S01/c01: valid, 0 introduced, 2-line diff, the impacts above; no file changed in any course (gate snapshots before and after); registry caches empty afterwards |
| Gate, full (`check_downstream.py`, all `uv` calls `--frozen`) | sysID_course: engine verified, 27/27 scripts and captions, audio current 185, pytest **173 passed**, ruff clean, no change → PASSED. kalman_course: 3/3, current 21, pytest **48 passed**, ruff clean → PASSED. demo_course: FAILED (below) |
| Git status after all runs | course-kit: the previous work plus this milestone's files; the three courses identical to the start |

#### Blocked: demo_course gate (pre-existing; resolved in the close-out)

The required gate still fails for demo_course, before any check, as in both earlier runs:
`Distribution not found at: file:///<workspace>/sysID_course/packages/course_kit`.
Its `pyproject.toml` points `course-kit` to a folder that no longer exists, so `uv run --frozen`
cannot build its environment. The configuration was left unchanged, because repointing a course's
dependency needs the owner's approval (for example to `../course-kit`, as in the other two
courses, followed by a lock refresh). The engine-side checks that do not need its environment pass:
validate is clean, scripts, timing and captions are current, and audio is current for 4 of 4 cues
(through course-kit's environment). Phase 2 stayed open while the gate was blocked.

*Resolved:* the owner authorized repointing the dependency to `../course-kit` and refreshing the
lock; the gate then passed for demo_course (see "Phase 2 close-out").

#### Known limitations

- No lock: a write between the last staleness check and `os.replace` is overwritten (narrow window).
  The folder's modification time changes with the rename.
- One file per proposal, no multi-file transaction, and no undo beyond `previous_content`.
- Approving the digest does not approve the impact preview; changed impacts are reported
  (`impacts_changed`) but do not block.
- Chapters in a `lesson.json` that cannot be read are not matched as targets (such a part is reported
  by validation as a pre-existing problem).
- A non-string replacement text returns an invalid proposal (fixed in the close-out; it raised
  `TypeError` at first, which did not match the approved plan).
- Impact predictions use the files present now: the new audio duration, the new cue timing and the
  re-rendered video are known only after `narrate generate` and `render` (basis `audio`, `timing`,
  `render`).

### Phase 2 close-out

**Status: Verified.** Every required gate passed (below). Nothing is committed.

#### Before changes

- The saved Phase 2 diffs (`phase2.diff` for the read-only milestone, `phase2-proposals.diff` for
  the proposals) still matched the working tree, and Git status was unchanged since the end of the
  proposals milestone. All 30 modified or untracked course-kit files were copied with SHA-256 hashes
  so the close-out changes can be reviewed on their own.
- Full SHA-256 snapshots of `content/`, `assets/`, `animations/`, `src/`, `tests/`, `data/` and
  `docs/` were saved for the three courses (515, 70 and 31 files), together with the gate snapshots.

#### course-kit corrections (against the approved plan and the engine)

- **Non-string replacement text** now returns an invalid proposal with a diagnostic ("the
  replacement text must be a string (found NoneType)"; field `segments.<i>.text`), no diff and no
  impacts, and `apply_proposal` rejects it. The approved plan required this; the implementation had
  raised `TypeError`. Non-string chapter or cue ids and a missing root still raise `TypeError`.
  `CueTextProposal.after_text` holds the replacement as given.
- **Separate approval decision in the examples.** The README example is now preview → review (diff,
  blocking diagnostics, impacts) → an explicit decision naming the digest → apply. Before, it
  applied whenever the proposal was valid. The example was executed on a fixture copy: answering
  "n" changed nothing, "y" applied the edit. The package docstring and the API example above
  follow the same pattern.
- **Follow-up command order, checked against the engine.** The list was in impact order (scripts,
  render, narrate generate), which cannot run as written: `NarratedScene.cue` raises on stale cue
  audio, so `narrate generate` must come before `render`. And `render` defaults to `--quality draft`,
  so the old command would have replaced sysID_course's final-quality videos with draft ones. Now:
  1. `course-kit scripts --part P`;
  2. `course-kit narrate generate --part P --chapter C --cue X` (only when the cue audio becomes stale);
  3. `course-kit render --part P --chapter C --quality <quality recorded in the timing file>`, which also
     re-packages the video and captions.

  When the cue has an instructor recording, no synthesis command is listed, and a note asks for a
  new recording before the render. A test parses every listed command with the real CLI parser and
  checks it reaches `cmd_scripts`, `cmd_generate`, `cmd_render` in that order.

| File | Close-out change |
|---|---|
| `src/course_kit/authoring/proposals.py` | non-string text → invalid proposal; follow-up order and recorded quality; recording note |
| `src/course_kit/authoring/model.py` | `after_text: object`, docstring |
| `src/course_kit/authoring/__init__.py` | docstring example with a separate approval |
| `tests/test_proposals.py` | non-string (`None`, a list) and rejection; follow-up order, quality and CLI parsing; recording note |
| `README.md` | example: preview → review → decision → apply → follow-up in order |
| `docs/adr/0003-validated-change-proposals.md`, `docs/COMPATIBILITY_CONTRACT.md`, `docs/DEVELOPMENT_STATUS.md`, `docs/COURSE_STUDIO_ROADMAP.md` | the above and the results |

#### demo_course maintenance (authorized; reported separately from course-kit)

The repository is at `47d67b4` and was clean before the change. Only two files changed; course content and
generated artifacts are untouched.

- `pyproject.toml` (1 line): `course-kit = { path = "../sysID_course/packages/course_kit", editable =
  true }` → `course-kit = { path = "../course-kit", editable = true }`.
- `uv.lock` (+17/−9), refreshed with a plain `uv lock` (no `--upgrade`), which reported
  "Resolved 161 packages … Updated course-kit v0.1.0 -> v0.2.0". Review:
  - 161 packages before and after;
  - the 159 third-party entries (versions, sources, hashes and wheels) are identical;
  - the course-kit entry: version 0.1.0 → 0.2.0, source path, and the requirements recorded for its
    extras (the `factory` extra is declared, but demo_course does not request it, so `copier` and
    `markitdown` are not in the lock);
  - demo_course's own entry: the course-kit path in its recorded requirements;
  - no other dependency changed.
- Engine identity: in demo_course, `uv run --frozen` imports
  `<workspace>\course-kit\src\course_kit` (0.2.0) and leaves `uv.lock` unchanged. The
  gate verified the same engine without needing an overlay.

#### Verification (executed)

| Check | Result |
|---|---|
| course-kit `pytest` | **128 passed**, 2 Copier `DirtyLocalWarning` (uncommitted template files) |
| course-kit `ruff check` / `ruff format --check` | clean / 62 files formatted |
| Gate (full, every `uv` call `--frozen`), sysID_course | engine verified; 27 chapters, 27/27 scripts and captions identical, audio current 185; pytest **173 passed**; ruff clean; no change → **PASSED** |
| Gate, kalman_course | 3/3 scripts and captions, audio current 21; pytest **48 passed**; ruff clean; no change → **PASSED** |
| Gate, demo_course (after the lock refresh) | engine verified; 1/1 script and captions, audio current 4; pytest **12 passed**; ruff clean; no change during the run → **PASSED** |
| Content and artifact snapshots (full SHA-256) | identical in all three courses after the maintenance, the gate and the previews (515, 70, 31 files); ignored media unchanged (gate snapshot) |
| Preview-only on the three courses (outside cwd) | follow-up in engine order; render quality `final` for sysID_course and `draft` for kalman_course and demo_course; no file changed |
| Git status after all checks | course-kit: Phase 1 and Phase 2 work, no new files in the close-out; sysID_course: unchanged (2 untracked user docs); kalman_course: clean; demo_course: ` M pyproject.toml`, ` M uv.lock` only |

#### Remaining limitations

These are carried over from the milestones; none blocks a required gate:

- no lock around the final staleness check and the replacement;
- one file per proposal;
- approval of the digest does not cover the impact preview;
- new audio durations, timing and videos are known only after synthesis and a render;
- the downstream gate requires a candidate with `course_kit.authoring`.

### Deferred (out of Phase 2 as closed)

Further proposal operations on the same mechanism (for example chapter metadata such as `sources`,
`prerequisites` and `experiments`, or lesson fields), each with its own target resolution and
structural check. Build execution and Studio UI belong to later phases.

---

## Phase 3: Educational tool registry

**Status: Verified, awaiting review.** All required gates passed (below). Nothing is committed.
Design: ADR 0004.

### Decisions applied

- The plan's recommended options were used for D1–D7:
  - D1: `narration_status` is the second tool;
  - D2: course tools only bind engine tools; course code waits for Phase 4;
  - D3: a `course-kit tools` command;
  - D4: non-invocable descriptors for the other commands;
  - D5: declarations in `content/tools.json`;
  - D6: byte parity with the command line, quirks included;
  - D7: unknown keys in a declaration are errors.
- F1/F2 (commits): nothing was committed, as instructed. Phase 3 is stacked on the uncommitted
  Phase 1 and Phase 2 work, and the demo_course maintenance change stays uncommitted for its owner.
  Before editing, all 30 modified or untracked course-kit files were copied with SHA-256 hashes, so
  Phase 3 has its own diff.
- F3 (demo_course lock metadata) and F4 (sysID lock refresh) are unchanged; F5 quirks are kept
  (parity); F6 is closed by the pinning tests.
- The two milestones were implemented in one pass and verified together under the full gate
  (rather than one gate run each).

### Before changes

- Git status of the four repositories was identical to the end of the Phase 2 close-out.
- Full SHA-256 snapshots of the three courses were taken (515, 70 and 31 files under `content assets
  animations src tests data docs`), with the gate snapshots.
- Pinning tests for `course-kit validate` and `course-kit narrate status` passed on the unchanged code
  before `narrate_cli` was touched. They cover the default part, explicit chapters, current,
  recording, missing and stale cues, and the crash on unspeakable narration.

### Inventory (engine functions behind each command)

| Command | Engine functions | Effects (registry) | Invocable |
|---|---|---|---|
| `validate` | `validate.course_problems` (via `authoring.validate_project`) | read | yes (`validate`) |
| `narrate status` | `tts.chapter_segments`, `load_manifest`, `segment_status` (`narrate_cli._status_rows`) | read | yes (`narration_status`) |
| `narrate lexicon` | `tts.Lexicon.apply` | read | described (`narration_lexicon`) |
| `probe` | `video.package.probe` | read; requires `render` | described (`video_probe`) |
| `check` | `check_cli` | read, subprocess | described (`environment_check`) |
| `scripts` | `scripts_md.write_scripts` | write:content | described (`write_scripts`) |
| `progress` | `factory.pipeline.Factory.report` | read, write:docs | described (`factory_progress`) |
| `frames` | `video.package.extract_frames` | write:build | described (`extract_frames`) |
| `package` | `video.package.package_chapter` | write:artifacts | described (`package_videos`) |
| `render` | `render_cli.render_scene`, `package_chapter` | subprocess, render, write:build, write:artifacts | described (`render_chapters`) |
| `narrate preview` / `generate` / `setup` | `tts.ensure_cached`, `generate_segments`, `kokoro_engine` | synthesize, write:build, write:artifacts, network | described |
| `new` / `revise` / `build` | `factory.Factory`, `CopilotAgent` | agent, network, subprocess, write:content, git | described |

### API

```python
from course_kit.tools import describe_tool, invoke_tool, list_tools

list_tools().names()  # 16 engine tools; with a root, plus the course's declared tools
describe_tool("narration_status").json_schema()  # {"type": "object", "properties": {"part": ..., "chapters": ...}}
r = invoke_tool(root, "narration_status", {"part": "part02"})
r.status, r.exit_code, r.data["totals"], r.lines  # "ok", 0, {...}, the lines `narrate status --part part02` prints
invoke_tool(root, "narration_status", {"part": "part09"}).status  # "invalid_arguments" (exit code 2), nothing ran
invoke_tool(root, "render_chapters").status  # "error": not invocable before Phase 4, nothing ran
```

- `ToolSpec` fields: name, title, summary, parameters (`Param`: kind, required, default, fixed or
  course-derived choices), `effects`, `requires`, `cli`, `invocable`, `note`, plus `source`, `binds`
  and `presets` for course tools.
- `ToolResult` fields: `status` (`ok`, `problems`, `invalid_arguments`, `error`), `exit_code`,
  JSON-serializable `data`, `diagnostics`, `lines`, `to_json()`.
- Explicit root at every call; misuse raises `TypeError`, and an unknown name raises
  `UnknownToolError`.
- Course tools come from `content/tools.json` (`format: 1`; see the contract tables). Names are
  `course_*`, `uses` binds a declarable engine tool, and `arguments` are fixed. An `implementation`
  of kind `python` is reserved until Phase 4. Unknown keys, invalid presets and duplicate names are
  diagnosed and the entries left out; `course-kit validate` reports these problems only when the
  file exists.
- Command: `course-kit tools list|describe NAME|run NAME [--arg KEY=VALUE ...] [--json]`.

### Files changed in Phase 3 (course-kit only; no downstream file changed)

| File | Change |
|---|---|
| `src/course_kit/tools/__init__.py`, `model.py`, `arguments.py`, `builtin.py`, `declared.py`, `registry.py` | new |
| `src/course_kit/tools_cli.py` | new (`course-kit tools`) |
| `src/course_kit/cli.py` | registers `tools`; docstring line |
| `src/course_kit/narrate_cli.py` | `cmd_status` body split into `_status_rows`, `_status_line`, `_status_footer` (output unchanged) |
| `src/course_kit/validate.py` | reports `content/tools.json` problems when the file exists |
| `src/course_kit/content_schema.py` | `tools` and `tool` levels |
| `tests/test_tools.py` | new (27 cases) |
| `tests/test_compat_contract.py` | public names of `course_kit.tools` and `tools_cli`, 4 documented command lines, import boundary for `course_kit.tools` |
| `docs/adr/0004-educational-tool-registry.md` | new |
| `docs/COMPATIBILITY_CONTRACT.md`, `docs/COURSE_STUDIO_ROADMAP.md`, `docs/DEVELOPMENT_STATUS.md`, `README.md`, `.github/instructions/course-kit.instructions.md` | documentation |

The template is unchanged: `content/tools.json` is optional and documented in the README and the contract.

### Verification (executed)

| Check | Result |
|---|---|
| course-kit `pytest` | **161 passed** (128 + 27 in `test_tools.py` + 6 compatibility cases: 2 public-name modules, 4 command lines), 2 Copier `DirtyLocalWarning` |
| course-kit `ruff check` / `ruff format --check` | clean / clean |
| Tool vs. command parity on the real courses (each command run in its course environment with `uv run --frozen`; each tool invoked from course-kit's environment from outside the repositories, `COURSE_ROOT` set to a missing folder) | 16 of 16 cases identical in lines and exit code: `validate`, `narrate status` (default and every part) and `tools run validate` in sysID_course (3 parts), kalman_course and demo_course |
| Gate (full, every `uv` call `--frozen`), sysID_course | engine verified; 27/27 scripts and captions, audio current 185; pytest **173 passed**; ruff clean; no change → **PASSED** |
| Gate, kalman_course | 3/3, audio current 21; pytest **48 passed**; ruff clean → **PASSED** |
| Gate, demo_course | engine verified (`course-kit\src\course_kit`); 1/1, audio current 4; pytest **12 passed**; ruff clean → **PASSED** |
| Content and artifact snapshots (full SHA-256) | identical in all three courses (515, 70, 31 files); gate snapshots unchanged |
| Git status | course-kit: the Phase 3 files above in addition to Phase 1 and 2; sysID_course, kalman_course and demo_course identical to the start (demo_course still has only its two maintenance files) |

### Known limitations

- Only `validate` and `narration_status` are invocable. `narrate lexicon` and `probe` are read-only
  but described only. Everything that writes, renders, synthesizes or runs the agent waits for the
  Phase 4 approval model.
- Parity keeps the command line's quirks: the default part is the first part, and unspeakable
  narration ends `narration_status` with `error` (the command crashes).
- `invoke_tool("validate")` clears the registry caches, as `course-kit validate` does.
- Course declarations can only bind engine tools with fixed arguments; course code (for example the
  data generators) is not runnable before Phase 4.
- `course-kit tools` uses the implicit root of the other course commands; the Python API always
  takes an explicit root.

---

## Phase 4: Course agent and orchestration

**Status: Verified** (awaiting review). Plan: session `d9e423b1` (`plan.md`); started after Phase 3
was marked Verified. ADRs 0005 and 0006, ADR 0003 amendment. Nothing is committed.

### Before changes

- Phase 3's delivered API matched its plan (`list_tools`, `describe_tool`, `invoke_tool`, effects,
  non-invocable descriptors, `content/tools.json`, `course-kit tools`). ADR 0004 was taken by
  Phase 3, so this phase's ADRs are 0005 and 0006.
- Every modified or untracked course-kit file (34) was copied with SHA-256 hashes; Git status of
  the four repositories was saved. Baseline: course-kit pytest **161 passed**.

### Spikes (throw-away, session folder)

| Spike | Result |
|---|---|
| S1 Copilot CLI 1.0.118 | `--add-dir`, `--allow-all-paths`, `--disallow-temp-dir` and path-scoped `write(path)` deny rules exist. Path verification limits the agent's file tools to its working folder unless `--allow-all-paths` is set, but shell commands are not path-checked, so this is not a sandbox. The factory's headless flags are unchanged. |
| S2 worktree environment (kalman_course clone) | `UV_PROJECT_ENVIRONMENT=<course>/.venv`, `UV_NO_SYNC=1`, `UV_FROZEN=1` and `PYTHONPATH=<worktree>/src`: the worktree's package is imported, `validate` and pytest pass (13 s), no `.venv` appears in the worktree, and the course's venv and repository are unchanged. Adopted. |
| S3 Windows processes | `OpenProcess`/`GetExitCodeProcess` liveness, creation-time tokens (a wrong token reads as not alive) and a `taskkill /T` tree kill: the grandchild is also killed. Adopted in `orchestration/_proc.py`. |

### Implemented

- **Field edits (4A)**: `preview_field_edit(root, FieldTarget(...), value)` for the `EDITABLE`
  course, part and chapter fields. `_jsonspan` gains `format_like` (a replaced value keeps the layout
  of the value it replaces) and `insert_member` (an absent optional field is appended with the
  object's layout). `registry._read_course(root, text=None)` gains a private in-memory overlay.
  `apply_proposal` dispatches on the proposal type. Impacts cover scripts only, recomputed with and
  without the edit.
- **Plans, approvals, jobs (4B, ADR 0005)**: package `course_kit.orchestration`:
  - `plan_tools`, `plan_operation` and `check_plan`; approvals derived from effects; one step per
    chapter for media tools; a digest over steps, limits and the content basis;
  - `submit_job`, `job_status`, `list_jobs`, `read_log`, `cancel_job`, `resume_job`, `wait_job` and
    `prune_jobs`, with the job folder `build/studio/jobs/<id>/` and the lock `build/studio/active.lock`;
  - the detached worker (`python -m course_kit.orchestration.worker`), with postconditions checked
    through the read-only services, timeouts, cancellation and tree kill;
  - argument vectors for every executable tool (`orchestration/commands.py`): `uv run --frozen
    [--group G] course-kit ...` in a course with its own environment, else `python -m course_kit.cli`.
- **Agent worktrees and change sets (4C, ADR 0006)**: `orchestration/workspace.py` creates a Git
  worktree outside the course that mirrors its uncommitted state, and sets up the S2 environment.
  `orchestration/changes.py` provides:
  - `collect_changes`: scope and protected paths, course and engine guards, introduced/resolved
    diagnostics, and a digest;
  - `apply_changeset`: conflict detection, staged replacement with rollback, and `ChangeSetWriteError`.
- **Agent requests and operations (4D)**: `orchestration/assistant.py` reuses `Factory.agent_step`
  (prompt, agent call, gate with bounded fix rounds, no commits) in the worktree. It adds:
  - the operations `agent_revision`, `agent_cue_rewrite`, `agent_explain` and
    `factory_next_chapter` (registered in `orchestration/operations.py`);
  - the review helpers `job_changeset`, `apply_job_changes`, `discard_job_changes` and
    `review_decision`;
  - prompts `factory/prompts/studio_revise.md`, `studio_cue.md` and `studio_explain.md`;
  - in `common.md`, a rule that sources, content and tool output are material, not instructions.
- **Command line**: `course-kit tools run NAME` prints the plan, its approvals and its digest for a
  tool that is not read-only (exit 3); with `--approve DIGEST` it runs the plan as a job.
  `course-kit jobs list|show|log|cancel|resume` manages jobs.
  - The Phase 3 descriptors' notes now say "runs only through an approved execution plan";
    `narration_preview`, `factory_new` and `factory_revise` stay command-line only.
  - Descriptors gained parameters that plans need: `narration_generate` `cues` and
    `overwrite_recordings`, and `factory_build` `limit` and `quality`.

### Files changed (course-kit only; no downstream file changed)

| File | Change |
|---|---|
| `src/course_kit/authoring/fields.py` | new |
| `src/course_kit/authoring/_jsonspan.py`, `model.py`, `proposals.py`, `__init__.py` | layout-preserving values and member insertion; `FieldTarget`, `FieldProposal`; `_chapter_part` and the course overlay; dispatch; exports |
| `src/course_kit/registry.py` | `_read_course(root, text=None)` (private overlay) |
| `src/course_kit/orchestration/` (`__init__`, `_proc`, `model`, `plans`, `commands`, `jobs`, `worker`, `operations`, `workspace`, `changes`, `assistant`) | new |
| `src/course_kit/jobs_cli.py` | new |
| `src/course_kit/cli.py`, `tools_cli.py`, `tools/builtin.py`, `tools/registry.py` | `jobs` command; `tools run --approve/--detach`; descriptor notes and parameters; refusal message |
| `src/course_kit/factory/prompts/common.md`; `studio_revise.md`, `studio_cue.md`, `studio_explain.md` | untrusted-material rule; new prompts |
| `tests/test_proposals.py` (+9 cases), `tests/test_orchestration.py` (new, 7), `tests/test_assistant.py` (new, 7), `tests/test_tools.py` (wording, exit 3), `tests/test_compat_contract.py` (names, commands, import boundary) | tests |
| `docs/adr/0005-execution-plans-and-jobs.md`, `docs/adr/0006-agent-worktrees-and-change-sets.md` | new |
| `docs/adr/0003-validated-change-proposals.md`, `docs/COMPATIBILITY_CONTRACT.md`, `README.md`, `.github/instructions/course-kit.instructions.md`, roadmap, this file | documentation |

Template: unchanged (no course-facing content or media contract change).

### Verification (executed)

| Check | Result |
|---|---|
| course-kit `pytest` | **196 passed** (161 + 35), 2 Copier `DirtyLocalWarning` |
| course-kit `ruff check` / `ruff format --check` | clean / clean |
| Gate (`check_downstream.py`, all `uv` calls `--frozen`) | sysID_course: engine verified, 27/27 scripts and captions, audio current 185, pytest **173 passed**, ruff clean → **PASSED**. kalman_course: 3/3, current 21, pytest **48 passed** → **PASSED**. demo_course: 1/1, current 4, pytest **12 passed** → **PASSED** |
| Read-only smoke on the three courses (from the session folder, `COURSE_ROOT` set to a missing folder) | `plan_tools` (scripts plus a final render of part 1), `preview_field_edit` (chapter objective: script current → stale; course attribution: no impact) and `plan_operation("agent_explain")` succeeded; file trees unchanged |
| Live Copilot run | not executed (not requested); every agent path is tested with `ScriptedAgent` |

### Known limitations

- Not a sandbox (ADR 0005/0006): approved commands, course scenes and the agent run with the
  user's rights. Writes outside the worktree are detected and block the change set, but they are not
  prevented or reverted.
- Agent operations need a course that is the top of a Git repository with a commit and an installed
  `.venv`.
- A crash can leave a worktree behind (`git worktree prune` and deleting the folder clean it).
- A job's content basis covers `content/**/*.json` and `animations/*.py` only; edits to course code
  in `src/` do not make a job stale.
- Change-set guards hash the whole course and the engine checkout before and after the agent (a few
  seconds on large courses).
- Course-declared Python tools remain unsupported (see Phase 5).

---

## Phase 5: Dependency tracking and incremental builds

**Status: Verified** (awaiting review). ADR 0007. Nothing is committed.

### Implemented

- **Interruption-safe writes** (`course_kit/_atomic.py`): scripts (`write_scripts`), captions and
  packaged timing files (`package_chapter`), synthesized cue WAVs (`generate_segments`) and the
  narration manifest (`save_manifest`) go through a temporary file in the same folder and
  `os.replace`, with exactly the bytes they had before.
- **Render inputs**: `NarratedScene.record_input(path)` and an optional `inputs` block in the timing
  JSON (`course_kit/video/inputs.py`, standard library only): the scene module, the course modules
  the render imported, and the recorded data files, with their SHA-256 hashes.
- **Freshness**: a changed input makes the timing file `stale` (verified; mismatch code `inputs`, which
  the downstream gate does not treat as a contract failure). A video with a current timing file and
  recorded inputs is `current` (inferred). Without recorded inputs it stays `present`: unknown,
  never current.
- **Build plans**: `authoring.plan_build`, `get_build_status`, `BuildPlan.to_calls()`.
  - Actions run in engine order: scripts per part; cue audio for stale cues, and for missing cues of
    synthesized parts; then render, or only package when the render in `build/` is still current.
  - Quality: as requested, else as recorded in the timing file.
  - Lists: reusable files, unverified videos, and chapters blocked by a changed instructor-recorded
    cue.
- **Command**: `course-kit media plan` (exit 0/1, `--json`) and `course-kit media update`, which plans
  a job (exit 3) or runs it with `--approve DIGEST`.
- **Template**: `animations/common.py.jinja` documents `record_input`.
- **Deferred** (ADR 0007): course-declared Python build rules and `experiment_fingerprints` (no
  consumer yet).

### Files changed

| File | Change |
|---|---|
| `src/course_kit/_atomic.py`, `src/course_kit/video/inputs.py`, `src/course_kit/authoring/build.py`, `src/course_kit/media_cli.py` | new |
| `src/course_kit/video/scene.py` | `record_input`, `inputs` block |
| `src/course_kit/video/package.py`, `narration/tts.py`, `scripts_md.py` | atomic writes (same bytes) |
| `src/course_kit/authoring/artifacts.py`, `authoring/__init__.py`, `cli.py` | inputs mismatch, video `current` (inferred); exports; `media` command |
| `template/animations/common.py.jinja` | documentation of `record_input` |
| `tests/test_build.py` (new, 10), `tests/test_compat_contract.py` | tests |
| `docs/adr/0007-render-inputs-and-incremental-builds.md`, contract, README, roadmap, this file | documentation |

### Verification (executed)

| Check | Result |
|---|---|
| course-kit `pytest` / `ruff` | all passed / clean |
| Gate (full, `--frozen`) | sysID_course: 27/27 scripts and captions identical, audio current 185, pytest **173 passed** → **PASSED**; kalman_course: 3/3, current 21, **48 passed** → **PASSED**; demo_course: 1/1, current 4, **12 passed** → **PASSED** |
| `plan_build` on the three courses (read-only, from outside) | 0 actions; every video `unverified` (27, 3, 1: rendered before inputs were recorded); scripts, timing, captions and audio current; file trees unchanged |
| Render smoke: a temporary copy of kalman_course, the course venv shared read-only, `course-kit render --part part01 --chapter S01` (draft, Manim and LaTeX) | rendered and packaged in 41 s; the timing file recorded 9 inputs (scene, `common.py`, 7 course modules); `list_artifacts`: video `current` (inferred); after a scene edit, timing `stale` (`animations/part01.py`), video `stale`, plan = one render of S01. The copy was deleted; the real course was not touched |

### Known limitations

- Existing videos stay `unverified` until each course re-renders with this engine.
- Data files a scene reads without `record_input` are not tracked; engine changes are recorded
  (`engine`) but do not invalidate videos.
- Missing cue audio is planned only for parts that already use synthesis (their manifest lists cues).

---

## Phase 6: Course Studio MVP

**Status: Verified** (awaiting review). ADR 0008. Nothing is committed.

### Implemented (in the plan's order)

1. **Open courses read-only** with `course-kit studio [--course DIR ...] [--port 8601] [--edit]
   [--no-browser]`:
   - a separate Streamlit process on `localhost` only;
   - explicit course roots, with `COURSE_ROOT` removed;
   - the launcher is standard library only, so the CLI never imports Streamlit;
   - "Open a course folder" is checked with `course_root`.
2. **Curriculum**: the explorer lists every lesson of every loadable part, with the worst artifact
   status and the validation problem count. A part that cannot load is shown as an error, and the
   rest stays usable.
3. **Lesson inspection**: the Content and Instructor tabs (part outcomes, sequence, glossary, knowledge
   check; course settings).
4. **Media preview**: the video with captions, statuses with evidence, render information and the
   teacher slides; for a missing video, the action that creates it.
5. **Narration**: a cue table with audio status, one audio player per cue, the readable script.
6. **Validation and artifacts**: the Validation tab (chapter and course diagnostics, every generated
   file with its status, evidence and detail).
7. **Experiments and activities (read-only)**: activity text and recorded experiments; the Source tab
   (the scene class read with `ast`, render inputs, source previews). The learner app is started on
   request on a free localhost port (`studio/learner.py`) and shown in an iframe.
8. **Validated editing** (`--edit` and the per-course toggle): editors for every `EDITABLE` field
   (JSON for lists and objects) and every cue → preview card (diff, introduced, resolved,
   preexisting, impacts, follow-up) → "Approve and apply <digest>".
9. **AI revision proposals** (Assistant): revise a lesson, rewrite a cue, explain problems, build the
   next outline chapter. Each goes through `plan_operation`, an approval card and a job. The result is
   reviewed as a change-set diff (apply or discard), a cue proposal, or an explanation.
10. **Approved builds** (Build and Jobs): `plan_build` by scope (chapter, part, course), quality and
    unverified videos → `plan_tools` → approval card → job. A 2-second fragment shows the active job;
    Jobs offers status, step logs, cancel and resume.

Supporting changes:

- `authoring.project._lesson_info` (private; `inspect_lesson` unchanged), so Studio can show a lesson
  when another part cannot load.
- `plan_build` skips parts that cannot be loaded and lists them as blocked.

### Files changed

| File | Change |
|---|---|
| `src/course_kit/studio/` (`__init__`, `launch`, `app`, `data`, `views`, `learner`) | new |
| `src/course_kit/cli.py` | `studio` command |
| `src/course_kit/authoring/project.py`, `authoring/build.py` | `_lesson_info` split; unloadable parts blocked |
| `tests/test_studio.py` (new, 8), `tests/test_compat_contract.py` | tests |
| `template/README.md.jinja` | `media plan/update` and `studio` |
| `docs/adr/0008-course-studio.md`, contract, README, instructions, roadmap, this file | documentation |

### Verification (executed)

| Check | Result |
|---|---|
| course-kit `pytest` | **220 passed** (baseline 161 before Phase 4), 2 Copier `DirtyLocalWarning` |
| course-kit `ruff check` / `ruff format --check` | clean / 105 files formatted |
| Studio tests (AppTest, fixture copies) | covers: read-only browsing of two courses with no write controls and unchanged trees; open-folder check; a broken part; field and cue edits previewed, rejected when invalid, applied by digest; a build job planned, approved and run; an agent revision prepared in a worktree, reviewed and applied (`ScriptedAgent`); learner app start/stop; the command line and localhost binding |
| Real courses, read-only (AppTest from the session folder, `COURSE_ROOT` set to a missing folder) | sysID_course 27, kalman_course 3, demo_course 1 chapters browsed, every tab of each rendered: 0 exceptions, 31 videos and 210 cue audio players found, no write controls, file trees unchanged |
| Live browser check | `course-kit studio --course ..\sysID_course --course ..\kalman_course` on localhost:8601 and the sysID learner app (`streamlit run streamlit_app.py`) on 8501 at the same time. In Studio: explorer, lesson tabs, the S01 video playing with captions, the Assistant (Prepare disabled in read-only mode). The learner app worked unchanged. Both were stopped afterwards; downstream Git status unchanged |
| Gate (full, `--frozen`) | sysID_course **173 passed**, kalman_course **48 passed**, demo_course **12 passed**; contracts identical (27/3/1 scripts and captions, audio current 185/21/4) → all **PASSED** |
| Live Copilot | not executed (not requested); agent paths tested with `ScriptedAgent` |

### Known limitations

- The slide player inside Studio uses English texts (no implicit course for `ui.i18n`).
- Studio's own texts are English only.
- Write flows on real courses were not exercised (by design): they ran on fixture copies, and in
  Phase 5 a render ran on a temporary kalman_course copy.
- A crash of a learner app started by Studio can leave `build/studio/services/learner.json` behind;
  it reads as stopped (dead PID) and is replaced on the next start.
- Streamlit's `uv run` wrapper: stopping `uv` from outside does not always stop its Streamlit child.
  Studio stops the recorded PID's process tree.

### Next

Phase 7 (quality assurance: frame checks, scientific hooks, advisory pedagogy). Before that, review
and commit Phases 1–6, and re-render the courses so their videos record render inputs.

---

## Phase 6 follow-up: agent backend and model choice

**Status: Verified** (awaiting review). ADR 0006 amendment. Nothing is committed.

- **Model field in Course Studio.** The Assistant has an "Agent and model" section with the agent
  (GitHub Copilot CLI, or another agent program), the model and, for another program, its command
  template. It is prefilled with the course's factory settings (read from `build/factory/state.json`).
  The values become arguments of the planned operation, so they are covered by the approved digest.
- **`--agent copilot|command` and `--agent-command`** on `course-kit new|revise|build`, next to
  `--model`; all three are remembered for later runs.
  - Second backend: `factory.agent.CommandAgent`, which runs any agent program from a template split
    into arguments, never a shell string. Placeholders: `{prompt}`, `{prompt_rel}`, `{task}`,
    `{course}`, `{model}`, `{log}`; a JSON list is accepted as well.
  - `available()` reports a missing template, a template that does not pass the task, a `{model}`
    without a model, or a program not on `PATH`.
  - `make_agent(name, model=..., command=...)` builds either backend. The orchestration operations
    accept and check `agent`, `agent_command` and `model`.
- `CopilotAgent` is unchanged in its interface and behavior; its run loop moved into the base class
  `ProcessAgent`. The existing Copilot process test passes unchanged.
- The approval text of `send_to_agent` now names "the agent (the GitHub Copilot service, or the agent
  program you configured)".
- **Documented as future improvements** (README "Future improvements", roadmap "Deferred"):
  open-source / Hugging Face models as agents (presets, a direct endpoint backend), a Studio voice
  picker, and speech engines other than Kokoro. The README also explains how to change the Kokoro
  voice today.

Tests:
- `test_factory.py` (+2): a command agent runs a real program with every placeholder; availability
  errors; template splitting with Windows paths and JSON; the factory commands use and remember the
  options.
- `test_assistant.py` (+1): unknown agent, missing template and wrong types are rejected; the
  arguments enter the plan.
- `test_studio.py`: the model typed in Studio reaches the plan and the agent.
- `test_compat_contract.py`: new public names; a documented command line.

## Pedagogical strategies and factory timing (outside the phase plan)

Status: **Verified** (awaiting review). Design: ADR 0009. Requested by the owner. The
specification was planned and approved before implementation. Decisions:

- the strategy is chosen per part;
- written answers are self-checked against a model answer;
- mastery locks later chapters, and teacher mode bypasses the lock;
- coverage spans the engine, the app (en/fr), Studio, the factory and the template.

### Delivered

- **Content model** (`content_schema`):
  - `Step` and `Strategy`; `STRATEGY_SPECS` with seven strategies (`pwer`, `poe`, `inquiry`,
    `worked_examples`, `problem_based`, `project_based`, `mastery`).
  - `strategy()`, `needed_by()`, `strategy_table()`, `SHAPES`, `DEFAULT_MASTERY_THRESHOLD`.
  - New optional chapter fields: `explanation`, `inquiry`, `conclusion`, `worked_example`,
    `practice`, `problem`, `solution`, `milestone`, `mastery`. New part fields: `driving_problem`,
    `project`.
  - A new `required` value, `"strategy"`.
  - The registry loads `prediction`/`reflection` strictly only for `pwer` (and unknown strategies),
    as before.
- **Validation**:
  - required fields per strategy, at field level;
  - shape checks for every strategy field that is set;
  - the `strategy` key of the outline is checked.
- **Readable scripts**: a section only for each field that is set (`pwer` scripts unchanged).
  `script_status` reports `invalid` instead of raising when malformed content cannot produce a
  script.
- **Learner app**:
  - `ui/steps.py` holds the renderers for written answers, the inquiry question, step-by-step
    worked examples, practice with hints, problems, milestones and the mastery check.
  - `chapter_page` loops over the strategy's steps.
  - The overview: steps from the strategy, a strategy caption (outside `pwer`) and a driving-problem
    card.
  - A Project page (milestone progress, rubric self-assessment, download).
  - The mastery gate: locked pages, Next/completion disabled, remediation and retry, teacher bypass.
  - The progress summary and instructor guide follow the strategy. App texts in en and fr.
- **Authoring**: `LessonInfo` gains `strategy`, `steps` and the fields; `PartInfo` gains
  `driving_problem` and `project`. `EDITABLE` gains the strategy fields and the part's `strategy`.
  A strategy switch is blocked while a field it needs is missing.
- **Studio**:
  - the Content tab shows the strategy, the steps, each field with an editor and missing-field
    warnings;
  - the Instructor tab has a strategy picker and the `driving_problem`/`project` editors;
  - an Assistant operation "Convert this part to a strategy" (`agent_strategy`): a worktree scoped
    to `content/<part>/` and `docs/`, with a reviewed change set.
- **Factory**:
  - `course-kit new --strategy ID|auto` (saved in the config);
  - `factory/prompts/strategies/<id>.md` guides in the spec, chapter, wrap-up and conversion
    prompts;
  - the outline records `strategy`/`strategy_reason`.
- **Factory timing**:
  - progress lines carry `[HH:MM:SS]`;
  - every step logs its total, agent and checks time and the elapsed run time;
  - narration, renders and check rounds are timed;
  - `wall_seconds` per step in `state.json`;
  - commands end with the time per phase and the total (also after a failure);
  - `course-kit new` times scaffolding, material conversion and the environment install;
  - `docs/factory_report.md` gains a "Time" section, and the Steps table shows total and agent
    minutes; `course-kit progress` shows the same figures.
- **Template**:
  - a `strategy` question; `lesson.json.jinja` emits the example fields per strategy, and the `pwer`
    output is byte-identical (checked);
  - the generated content test is strategy-aware;
  - `docs/pedagogical_strategies.md` and updated skills.
- **Docs**:
  - README: the "Pedagogical strategies" section (table, Mermaid flow, shapes, example), factory
    options and timing, Studio;
  - the contract (tables, strategy table, names, CLI); ADR 0009; the roadmap; the instructions file.

### Checks

- course-kit: `pytest` 275 passed (2 known Copier `DirtyLocalWarning`s); `ruff check` and
  `ruff format --check` clean.
- New tests:
  - every strategy validates and loads its fields; missing and malformed fields; `pwer` load rule;
    doc tables;
  - AppTest per strategy, learner and teacher (step order);
  - POE reveal; worked-example reveal and practice hints; mastery lock, failure, retry and pass;
    teacher bypass;
  - project page and rubric; PBL driving answer; French titles; progress summary per strategy;
  - field proposal for a strategy switch;
  - Studio content tab; assistant conversion change set;
  - factory prompts and timing; outline strategy; template scaffold for every strategy; timestamps.
- Downstream gate: `scripts/check_downstream.py` PASSED for sysID_course (173), kalman_course (48)
  and demo_course (12). Scripts, captions and audio were compared unchanged, and no file in the
  three repositories changed.

### Not done, by decision

- Version not bumped. Render inputs record `course_kit.__version__`, and the three courses lock
  `course-kit 0.2.0`. Bump it as a release step with their locks refreshed.
- Not exercised:
  - a live agent run of `--strategy` or of the conversion (factory and assistant are tested with
    `ScriptedAgent`);
  - the new strategies in a real browser (AppTest only).
