## Task: finish $part_id ("$part_title")

Every chapter of this part is built. Finish the part:

1. In `content/$part_id/lesson.json`: final `learning_outcomes`, `glossary` (every key term the
   narration introduces), `teaching_sequence`, `knowledge_check` (5 to 8 questions covering the
   whole part, each with `correct` and `explanation`; `closing_prompt` with two `___` blanks) and
   `next_preview` (preview of the next part from `docs/course_outline.json`, or a closing message
   if this is the last part). Check every activity's `try_this` and `teacher_notes`.
2. Update `README.md` (parts table: chapters, scene classes, activities; commands).
3. Use the skill `review-course-part` to review the part from the learner and teacher
   perspectives without rendering anything, fix what you can, and write
   `docs/${part_id}_implementation_status.md`.
4. Check that every chapter has the fields of the part's pedagogical strategy and that they form
   a coherent progression (for example milestones that build on each other, mastery questions
   that measure each objective); finalize the part-level strategy fields (`driving_problem`,
   `project`) when the strategy needs them.

$strategy_guide
