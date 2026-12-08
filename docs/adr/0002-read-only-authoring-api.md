# ADR 0002: Read-only authoring services with an explicit root, fresh reads and graded artifact evidence

Status: accepted for the Phase 2 read-only milestone (awaiting review) · 2026-12-07.
Amended by ADR 0003: the inspection, artifact and validation services stay read-only;
`apply_proposal` is the one writer in `course_kit.authoring` and writes only an approved proposal.

## Context

Course Studio and the course agent need programmatic access to a course's state: its content,
metadata, generated files and validation results. They must work on several courses in one
process. Phase 0 recorded that the engine assumes a course root from `$COURSE_ROOT` or the working
folder, and that `registry` caches loaded specs per root string. The comparisons that tell whether
generated files are up to date lived only in the downstream gate script. Validation returned plain
strings. The services must not change existing behavior or files, and must not pull in Streamlit,
Manim or the speech stack.

## Decision

1. **A new package, `course_kit.authoring`**, with standard-library imports only. It builds on
   `registry`, `validate`, `content_schema`, `scripts_md`, `video.package.build_vtt` and (lazily,
   when called) `narration.tts`, and does not copy their logic.
2. **Explicit root.** Every entry point takes `root` as its first, required argument and resolves
   it with `course_root(root)`. The root must contain `content/course.json`, otherwise
   `NotACourseError` is raised. `$COURSE_ROOT` and the working folder are never consulted, except
   that a relative path is relative to the working folder, as for any path argument.
3. **Fresh reads.** The registry's loading code moved into private uncached readers
   (`_read_course`, `_read_part`). The cached `_load_course`/`_load_part` call these readers, so
   cached behavior is identical. The services read every file again on each call and neither use
   nor fill the caches, so an edit is visible at once and no stale cache is shared between courses.
   Exception: `validate_project` reuses `validate.course_problems`, which (like
   `course-kit validate`) clears and refills the registry caches.
4. **Read-only.** No file, folder or cache is written, no subprocess is started (Git is detected
   by the presence of `.git`) and no course code is imported. A test compares a whole course tree
   (size, modification time and SHA-256 of every file and folder) before and after every call.
5. **Structured validation without new checks.** `validate.course_problems(root)` returns
   `Problem` records (message, file, part, chapter, field). Each problem is tagged where it is
   emitted. `validate_course` returns their messages, so the CLI output is byte-identical.
6. **Graded artifact evidence.** Every artifact status records how it was established:
   `verified` (compared with what the engine derives from the current content), `inferred`
   (derived from another verified artifact) or `presence` (only existence is known). Videos are
   never decoded. A video is `stale` (inferred) only when the timing file packaged with it is stale,
   otherwise `present`.
7. **One set of comparisons.** `authoring.artifacts` holds the script, timing, caption and audio
   comparisons. `scripts/check_downstream.py` calls them and still fails only on engine-contract
   drift (`keys`/`cues` timing mismatches, script and caption differences, stale synthesized audio),
   with unchanged messages and summary. The additional freshness evidence (changed narration text or
   cue audio since a render) is reported by `list_artifacts`, not enforced by the gate.

## Consequences

- Several courses can be inspected in one process (verified on the fixture copies and on
  sysID_course, kalman_course and demo_course).
- The gate now imports `course_kit.authoring` from the candidate, so it can no longer check a
  candidate checkout older than Phase 2.
- Fresh reads parse the content again on every call. All six calls on sysID_course (27 chapters,
  185 cues) took 2.3 s together on a cold first run and 0.4 s when repeated, mostly spent comparing
  scripts and captions and reading WAV headers. Callers that need speed can cache results themselves.
- `validate_project` still has the global cache side effect of `course-kit validate`. Removing it
  would mean changing `validate`'s loading, which is deferred until a caller needs it.
- Result types are frozen dataclasses. Nested JSON values (questions, glossary) are plain
  dicts/lists read for that call, so changing them affects nothing else.
- Change proposals (write operations) will be separate, validated services (rest of Phase 2) and
  do not change this read-only surface.
