# Course Studio roadmap

Evolve course-kit into an AI-native course development platform and, on top of it, the
**Course Studio** authoring application, without breaking existing courses. This file is the
authoritative roadmap; `DEVELOPMENT_STATUS.md` holds the detailed report of each phase. The
original master specification (an untracked copy in `sysID_course/docs/COURSE_STUDIO_ROADMAP.md`)
is a historical reference, not a second roadmap.

Statuses: Not started · In progress · Implemented (code done, checks pending) · Verified (checks
executed in both repositories) · Blocked.

## Layers

1. **Engine** (exists): registry, validation, lesson shell, narration, Manim support, packaging,
   template, factory.
2. **Authoring services** (Phase 2): framework-independent Python services for inspection,
   validation, artifacts, build planning and execution, reusing the engine.
3. **Course agent** (Phase 4): the factory extended into an orchestrator with approvals, limits
   and resumable jobs; Copilot CLI first, scripted agents in tests.
4. **Course Studio** (Phase 6): a separate local authoring app on the services; never required by
   learner apps.

## Phases

| Phase | Goal | Status |
|---|---|---|
| 0 | Baseline, compatibility contract, regression protection, downstream gate | **Verified** (reviewed and approved; commit `92d91b0`) |
| 1 | Document and stabilize course/lesson/narration contracts; optional metadata only with a concrete use | **Verified** (awaiting review) |
| 2 | Programmatic authoring API (read-only first, then validated change proposals) | **Verified** (awaiting review): read-only services and the first validated change proposal (replace a narration cue's text); full gate passed for sysID_course, kalman_course and demo_course (demo_course's dependency repointed to `../course-kit` with the owner's authorization) |
| 3 | Educational tool registry wrapping existing CLI capabilities; course-declared tools | **Verified** (awaiting review): `course_kit.tools` with `validate` and `narration_status` (byte parity with the commands), descriptors with effects for every other command, `content/tools.json` declarations, `course-kit tools`; full gate passed for sysID_course, kalman_course and demo_course |
| 4 | Course agent and orchestration: plans, approvals, limits, resumable jobs | **Verified** (awaiting review): field-edit proposals; `course_kit.orchestration` (plans with digests, approvals from effects, detached job worker with postconditions, cancel/resume); agent worktrees and reviewable change sets; Studio operations (revision, cue rewrite, explanation, next factory chapter); `course-kit jobs`, `tools run --approve`; full gate passed for the three courses |
| 5 | Dependency tracking and incremental builds reusing cache keys, fingerprints and manifests | **Verified** (awaiting review): render inputs in timing files, conservative video freshness, `plan_build` / `course-kit media plan|update`, atomic media writes; full gate passed; course-declared build rules deferred (ADR 0007) |
| 6 | Course Studio MVP (read-only first, separate entry point) | **Verified** (awaiting review): `course-kit studio` (localhost, read-only unless `--edit` + per-course toggle): explorer, lesson workspace (content, narration, video, activity and learner-app preview, instructor, source, validation), validated edits, AI proposals with change-set review, approved builds and jobs; real-course read-only and live browser checks; full gate passed |
| 7 | Quality assurance: structural, visual (frames), scientific hooks, advisory pedagogy | Not started |
| 8 | Prove generality with an independent course (state and parameter estimation), then a second subject | Not started |
| 9 | Long-term extensions (MCP, exports, LMS, further agents) | Not started |

## Deferred, with reasons

- **Narration segment extensions** (Phase 1 review): segments keep rejecting unknown keys, which
  catches misspelled properties. When a concrete feature needs per-cue metadata, add one explicit
  optional mapping (for example `metadata`) rather than accepting arbitrary keys.
- **Content migration tooling**: only when an incompatible schema change (version 2) exists.
- **Other pedagogical shells**: done outside the phase plan (ADR 0009, `DEVELOPMENT_STATUS.md`
  "Pedagogical strategies"): `poe`, `inquiry`, `worked_examples`, `problem_based`, `project_based`
  and `mastery` beside the default `pwer`. Still deferred: per-chapter strategies, AI grading of
  written answers, and keeping answers or mastery across sessions (an LMS concern, Phase 9).
- **Refreshing `sysID_course/uv.lock`**: a separate maintenance operation with its dependency
  differences reviewed; until then every downstream `uv` call uses `--frozen`.
- **Further change-proposal operations**: cue text and the `EDITABLE` course, part and chapter
  fields exist (Phase 4); new cues, activities or knowledge-check questions reuse the ADR 0003
  mechanism when a consumer needs them.
- **Course-declared build rules and Python tools** (Phase 5, ADR 0007): no course needs them yet;
  renders record the course modules they import, and scenes record data files with `record_input`.
- **Invocable tools that write, render, synthesize or run the agent, and course-code tools**
  (Phase 3): described in the registry with their effects; invocation needs the Phase 4 approval
  model. `narrate lexicon` and `probe` are read-only and can be wrapped when a consumer needs them.

- **Open-source / Hugging Face models as agents** (Phase 9 "further agents"): `--agent command` already
  runs any agent program (including ones using local open-source models); tested presets, a direct
  OpenAI-compatible endpoint backend and usage reporting are future work (README "Future improvements").
- **Voice selection in Course Studio and other speech engines**: the Kokoro voice is changed in
  `content/narration_tts.json` today; a Studio voice picker with preview, and engines other than
  Kokoro-82M (behind the existing `SpeechEngine` interface), are future work.

## Rules that apply to every phase

- Generic infrastructure lives in course-kit; subject matter stays in the course repositories.
- Changes are additive (`COMPATIBILITY_CONTRACT.md`); incompatible changes need approval first.
- A phase is complete only after the cross-repository gate: course-kit `pytest`, `ruff check` and
  `ruff format --check`, then `scripts/check_downstream.py` against every available course, and a
  review of the Git diffs in both repositories.
- No commits, pushes or publication without permission; no live LLM or rendering in normal tests.
- Consequential decisions get an ADR in `docs/adr/`.
