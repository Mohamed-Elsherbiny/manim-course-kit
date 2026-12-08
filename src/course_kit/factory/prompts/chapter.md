## Task: build chapter $chapter_id "$chapter_title" of $part_id

Follow the skill `add-course-part` restricted to this one chapter, with the skills
`author-narration`, `author-manim-scene` and `build-activity`. Specification:
`docs/${part_id}_specification.md`. Outline entry:

```json
$chapter_json
```

Sources for this chapter: $sources. Read them before writing.

Build, in this order:

1. Numerical core in `src/$package/core/` (no Streamlit/Manim imports) and the per-part glue in
   `src/$package/course/$part_id.py`, with unit tests (`tests/test_${part_id}_core.py`).
2. Lesson content in `content/$part_id/lesson.json`: the chapter with the fields its pedagogical
   strategy needs (see below), its activity (`try_this`, `teacher_notes`) and narration
   `content/$part_id/narration/$chapter_id.json`
   (about 6 to 10 cues of 25 to 45 words, one animation beat each; plain speakable prose). Set the
   chapter's optional `sources` to the files under `sources/` that it actually uses (paths as in the
   outline, for example `sources/md/notes.md.md`).
3. The scene class in `animations/$part_id.py` (a `NarratedScene` with `part_id`/`chapter_id`,
   one `with self.cue(...)` block per cue, content above `CAPTION_SAFE_Y`).
4. The activity in `src/$package/ui/` registered in `render_lab`, with an AppTest test.
5. The chapter's coding `exercises` as the guide below says, checked with
   `uv run course-kit exercises check --part $part_id`.
6. Run `uv run course-kit scripts --part $part_id` to refresh the readable script.

$first_chapter_note
Keep the chapters already built ($built) unchanged unless this chapter requires a shared change.
The part-level fields of lesson.json (`title`, `short_title`, `teaching_sequence`,
`learning_outcomes`, `glossary`, `knowledge_check`, `next_preview`) must stay valid at all times:
extend them so they cover every chapter built so far (the part wrap-up step finalizes them).

$strategy_guide

$exercise_guide
