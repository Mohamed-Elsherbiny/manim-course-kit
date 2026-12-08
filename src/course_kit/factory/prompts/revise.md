## Task: revise the course after the author's review

The author reviewed the current state (outline, specification, built chapters, videos) and asks
for the following changes:

<feedback>
$feedback
</feedback>

Apply the feedback everywhere it matters: `docs/course_brief.md`, `docs/course_outline.json`
and `.md`, the specifications, and the chapters already built ($built): lesson content,
narration, scenes, activities, core code and tests. Keep chapter ids of built chapters stable
unless the feedback requires otherwise. Record the changes in `docs/decisions.md`.

Sources recorded for the built chapters (`sources` in lesson.json); read the ones the feedback
concerns before changing a chapter, and keep each chapter's `sources` up to date:

$chapter_sources
