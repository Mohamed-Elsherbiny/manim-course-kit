---
name: review-course-part
description: "Review a finished or in-progress course part from the learner and teacher perspectives and record its implementation status: specification coverage, wording rules, media sync, activities, accessibility and tests. Use when asked to review, audit, check quality or report status of a course part."
---

# Review a course part

Produce two documents and fix only what the user approves.

## 1. Walkthrough

Start the app (`uv run streamlit run streamlit_app.py`) or use AppTest, and go through the part in
**Learner** mode, then in **Teacher** mode:

- Overview: outcomes, chapter cards, durations, glossary, "continue" button.
- Each chapter: the steps of the part's strategy (`docs/pedagogical_strategies.md`; by default
  prediction → narrated video with captions and transcript → activity (`try_this` prompts work
  with the defaults) → reflection); navigation and completion. Written answers reveal a model
  answer only after the learner writes; mastery parts lock later chapters until the check passes
  (teacher mode opens them); project parts end with a Project page.
- Knowledge check: scoring, retry, closing statement, next preview, progress download.
- Teacher mode: instructor guide (answers, timings, data note), teacher notes, silent slides with
  speaker notes, teacher-only data.

## 2. Checks against the specification

- Every learning outcome is taught by a chapter and checked by a question.
- Narration and labels follow the part's wording rules (search for forbidden terms).
- Video matches narration: captions equal the narration word for word, cues in order, no text
  under the caption area, no overlaps (inspect frames with `course-kit frames`).
- Numbers shown in videos equal the app's default results (same datasets and fits).
- Activities: explicit fit buttons, training-only estimation, invalidation, reset, teacher gating.
- Accessibility: color never the only cue, readable font sizes, captions available.
- `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .` pass.

## Outputs

- `docs/course_review.md` (append a section for the part): learner perspective, teacher
  perspective, changes made, recommendations not changed.
- `docs/<part>_implementation_status.md`: delivered items, default results table, checks performed
  (commands and outcomes, tested versions), outstanding items.
