# ADR 0001: Downstream regression gate as a read-only script with a candidate overlay

Status: accepted (Phase 0) · 2026-12-07

## Context

`sysID_course` installs course-kit editable from `../course-kit`, so every engine edit reaches it
at once. The roadmap requires checking existing courses against a candidate engine, confirming
which `course_kit` the course actually imports, and never repointing the course's dependency
configuration or editing its files. The engine's normal tests must not need the sibling repository.

## Decision

- Add `scripts/check_downstream.py` (repository tooling, not part of the installed package).
- Run everything inside the **course's own environment** with `uv run --frozen`, so a lockfile
  that lags engine metadata is never rewritten.
- Verify the engine identity first. If the course environment imports a different checkout, layer
  the candidate with `uv run --with-editable <candidate>` for that run only, then verify again.
- Check deterministic engine outputs against the course's real artifacts: generated scripts and
  captions must be byte-identical, no synthesized cue may become stale, and `validate` must be clean.
  These outputs are text produced by deterministic code, so exact comparison is appropriate.
  Floating-point results remain the course's own tests' business, with their tolerances.
- Fail if the run changed the course's Git status or `uv.lock`.

## Consequences

- Any course can be checked; nothing in the engine names `sysID_course`.
- Testing a worktree or branch of course-kit needs no change in the course.
- A deliberate engine regression (caption line width 48 → 40) was caught on all 27 caption files.
- Media rendering and speech synthesis are not part of the gate. They remain targeted, manual
  smoke checks.
- If an intended engine change alters scripts or captions, the gate reports it. The course owner then
  regenerates (`course-kit scripts`, `course-kit package`) as a deliberate, reviewed change.
