---
name: outline-from-materials
description: "Plan a course from the author's source material (slides, LaTeX, documents, notebooks, code converted under sources/): course brief, parts, chapters, activities and their source mapping in docs/course_outline.json and .md. Use when asked to outline, plan or restructure a course from existing material, or when sources/ changed."
---

# Outline a course from source material

`course-kit new` converts the author's files into `sources/`: `sources/digest.md` (one entry per
file with its headings), `sources/md/<file>.md` (Markdown conversions), `sources/images/`
(figures, including pictures embedded in slides and documents) and `sources/index.json`. An
optional author brief (`brief.md` in the material) is listed in the digest and overrides
inferences. To add material later, run `course-kit new <materials> <this course>` again: only new
or changed files are converted.

1. **Read** the brief, then the digest, then the sources (skim headings of long files; read the
   parts you need; look at the figures that the text depends on).
2. **Brief** → `docs/course_brief.md`: audience and prerequisites, goals, tone, central versus
   supporting material, notation and units used by the author, recurring examples, wishes.
3. **Structure**: parts of six to ten chapters of 1.5–2.5 minutes. One chapter = one idea + one
   concrete example that can be animated and explored with a small numerical experiment. About
   one activity per chapter (two consecutive chapters may share one). Keep the author's order
   unless the pedagogy clearly needs another.
4. **Ids**: parts `part01`, `part02`…; part01 chapters `S01`… and activities `A01`…; part NN
   chapters `PNNS01`… and activities `PNNA01`…; chapter ids unique across the course.
5. **Write** `docs/course_outline.json` (schema below; `course-kit validate` checks it) and
   `docs/course_outline.md` (a table per part: chapter, key idea, example, activity, sources;
   then the open questions).
6. **Register** only the parts that already have content in `content/course.json`; update
   `title`, `page_title` and `attribution` (credit the author's material).

```json
{
  "title": "…", "language": "en",
  "parts": [{"id": "part01", "title": "…", "summary": "…",
             "chapters": [{"id": "S01", "title": "…", "activity_id": "A01", "activity_title": "…",
                           "objective": "…", "key_idea": "…", "example": "…",
                           "sources": ["sources/md/<file>.md#<section>"]}]}],
  "open_questions": ["…"]
}
```

Rules: titles, objectives and summaries are in the course language (`language` in
`content/course.json`); `docs/` prose stays in English. Rewrite rather than copy the material;
credit third-party sources in `attribution`. Record assumptions in `docs/decisions.md`.
