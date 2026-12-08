# ADR 0003: Validated change proposals (preview, then approved apply)

Status: accepted for the first Phase 2 change operation (awaiting review) · 2026-12-07

## Context

The read-only services (ADR 0002) let a tool see a course, but authors and later the course agent
also need to change content without bypassing validation or silently invalidating generated
media. The first operation is the most frequent authoring edit: replacing the text of one
narration cue. Content files are hand-formatted JSON (inline arrays, CRLF or LF), and existing
courses carry pre-existing validation problems that unrelated edits must not be forced to fix.
The change must not alter any existing behavior, file format or command.

## Decision

1. **Two steps.** `preview_cue_text(root, chapter_id, cue, text)` returns a frozen `CueTextProposal`
   and writes nothing. `apply_proposal(root, proposal, *, approve)` is the only function in
   `course_kit.authoring` that writes, and it writes one file.
2. **What approval means.** `proposal.digest` is a SHA-256 over the resolved root, the target file,
   its current hash (`base_sha256`), the new content hash (`after_sha256`), the part, chapter and
   cue, and the old and new text. Approving the digest approves exactly that file change. The diff,
   diagnostics and impacts are a review aid outside the digest, because they also depend on other
   files (audio, timing, the rest of the course) that can change independently.
3. **Fresh recomputation at apply.** Apply resolves the target, rebuilds the edit, re-validates and
   recomputes the impacts from fresh reads. It rejects before writing when:
   - the root differs;
   - the target no longer resolves (`StaleProposalError`);
   - the file hash differs from `base_sha256` (`StaleProposalError`);
   - `approve` differs from the proposal's digest or from the digest recomputed now (a wrong
     approval or a tampered proposal);
   - the edit is invalid.

   The recomputed impacts are returned with `impacts_changed`. Changed impacts do not block, because
   the approved file change is unchanged; approving the impact preview itself is not part of the digest.
4. **Unambiguous, in-course targets.** The chapter id must name exactly one chapter (across all
   readable `lesson.json` files), and the cue id exactly one segment of the raw narration JSON. The
   narration file, resolved through links and junctions, must lie inside the resolved course root;
   a part whose `lesson.json` resolves outside the root is not searched. Otherwise
   `ProposalTargetError` is raised. This matters because the blocking rule (6) tolerates pre-existing
   duplicates.
5. **Surgical edit.** Only the characters of the one JSON string value are replaced
   (`authoring/_jsonspan.py`, with last-key-wins semantics like `json.loads`), and new text is
   written as UTF-8 characters. The result must parse to the original data with only that text
   changed. Formatting, key order, line endings, unknown keys and every other value stay byte-identical.
6. **Blocking rule: introduced problems only.** The whole course is validated twice with the existing
   checks (`validate._course_checks`, with fresh loaders and the proposed file held in memory through a
   private registry overlay): once as it is, once with the edit. Problems present only with the edit
   (counted as a multiset) block. Pre-existing and resolved problems are reported and do not block.
   The proposal itself also blocks when the text is empty or unchanged, and when validation could not
   check the edited chapter (its part cannot be loaded, or the narration settings cannot), since
   comparing two unchecked states would let anything through.
7. **Explicit write outcome.** Every rejection happens before the file is replaced and raises
   (`ProposalRejected`, `StaleProposalError`); nothing is written. If the replacement itself fails,
   `ProposalWriteError` (`written=False`) is raised and the original file is intact. Once
   `os.replace` succeeds, apply never raises. It returns `AppliedProposal(written=True, verified,
   problems, previous_content, artifacts, artifacts_error, ...)`, so the caller knows the file changed
   and can restore `previous_content` if verification failed. The artifact status comes from the
   chapter-level helper (`chapter_artifacts`), so an unrelated broken part, which the blocking rule
   deliberately permits, cannot make the report fail.
8. **Guarantee: atomic file replacement with a last-minute staleness check.** The new content is
   written to a temporary file in the same folder, flushed and synced. The target's hash is checked
   once more, and the temporary file then replaces the target with `os.replace`. There is no lock: a
   program writing the file between that last check and the replacement would be overwritten. This
   window is narrow and documented. The folder's modification time changes with the rename.
9. **Caches.** Preview neither uses nor fills the registry caches. Apply clears them after a successful
   replacement, so later loads in the same process see the new text.
10. **Impacts with a basis.** Each artifact of the edited chapter gets its status now and the status
    `list_artifacts` will report right after apply (same evidence model as ADR 0002), plus the
    `basis` of that prediction:
    - `text`: follows from the proposed text and existing files. This covers the regenerated
      script, the cue's audio key, the timing text mismatch and unaffected cues.
    - `audio`: depends on audio not yet produced, such as an instructor recording of the old text.
    - `timing`: captions, whose new content depends on a re-render's timing.
    - `render`: the video.

    The follow-up commands are listed and never run. They are ordered as the engine requires:
    `course-kit scripts`, then `course-kit narrate generate ... --cue` (`NarratedScene.cue` refuses to
    render a cue whose audio is stale), then `course-kit render` at the quality recorded in the
    chapter's timing file (`render` defaults to draft and also re-packages the video and captions).
    When the cue has an instructor recording, a note asks for a new recording before the render.

## Consequences

- Authors and tools can make the most common narration edit with validation and an impact preview,
  without reformatting files or fixing unrelated problems first.
- The validation body became `validate._course_checks(root, read_course, read_part)`. `course_problems`
  and `validate_course` keep their behavior (identical output on the 12 saved cases).
  `registry._read_part` gained an optional private `texts` overlay.
- A replacement that is not a string returns an invalid proposal with a diagnostic (no diff, no
  impacts), so callers handle every bad text the same way; non-string ids remain a `TypeError`.
- Approval is a separate decision by a reviewer after reading the proposal; `valid` only says that
  the proposal can be approved.
- Other operations (chapter metadata, new cues, lesson fields) need their own target resolution and
  structural check; this mechanism (digest, fresh recomputation, introduced-only blocking, atomic
  replacement, explicit outcome) is meant to be reused for them.
- Not covered: concurrent writers during the final window (no lock), edits spanning several files
  (no transaction), and undo beyond `previous_content`.

## Amendment (Phase 4): field operations

`preview_field_edit(root, FieldTarget(level, field, part_id, chapter_id), value)` reuses this mechanism
for the fields in `authoring.EDITABLE`:

- course `title`, `page_title`, `attribution`;
- part `title`, `learning_outcomes`, `teaching_sequence`;
- chapter `title`, `objective`, `prediction`, `reflection`, `sources`, `prerequisites`, `experiments`.

It follows the same rules as cue text:

- unambiguous in-course targets;
- a surgical edit: only the value's characters change. A replaced list or object that spanned
  several lines keeps its indentation, and an absent optional field is appended to its object with
  the surrounding layout;
- double validation, with `course.json` overlaid in memory (`registry._read_course(root, text)`)
  or `lesson.json` (the existing part overlay);
- introduced-only blocking, plus a value of the wrong kind, an unchanged value, an empty string
  (except `attribution`), or a part that cannot be validated;
- a digest over the file change and the old and new values;
- fresh recomputation at apply.

Impacts are the scripts whose content changes (recomputed with and without the edit). The only
follow-up is `course-kit scripts --part P`. `apply_proposal` dispatches on the proposal type.
