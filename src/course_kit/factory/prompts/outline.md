## Task: course brief and outline from the author's material

1. Read `sources/digest.md`, the author brief (if any) and then the source files. Skim large files
   first (headings), then read what you need. Look at a few images in `sources/images/` when the
   text refers to figures.
2. Write `docs/course_brief.md`: title, audience and prerequisites, overall goals, tone, what
   material is central and what is supporting, the notation conventions found in the sources,
   recurring examples or case studies, and anything the brief asks for.
3. Plan the course in parts. A part has $chapters_hint video chapters of 1.5 to 2.5 minutes and
   about one interactive activity per chapter (two consecutive chapters may share one activity).
   Each chapter teaches one idea with a concrete example that can be animated and explored with a
   small numerical experiment (sliders, buttons, plots). Follow the order of the material unless
   the pedagogy clearly needs another order. $parts_hint
   $strategy_instructions
4. Write `docs/course_outline.json` exactly in this schema (ids are fixed by the rules below):

   ```json
   {
     "title": "Course title in the course language",
     "language": "$language",
     "parts": [
       {
         "id": "part01",
         "title": "Part title in the course language",
         "summary": "One or two sentences.",
         "strategy": "pwer",
         "strategy_reason": "Why this pedagogical strategy fits the part.",
         "chapters": [
           {
             "id": "S01",
             "title": "Chapter title",
             "activity_id": "A01",
             "activity_title": "Activity title",
             "objective": "What the learner can do after the chapter.",
             "key_idea": "The single idea of the chapter.",
             "example": "The concrete example, animation and experiment.",
             "sources": ["sources/md/<file>.md#<section>", "..."]
           }
         ]
       }
     ],
     "open_questions": ["Questions for the author that you resolved with an assumption."]
   }
   ```

   Ids: parts `part01`, `part02`, ...; chapters of part01 `S01`, `S02`, ... and activities `A01`, ...;
   chapters of part NN (NN >= 02) `PNNS01`, ... and activities `PNNA01`, ... (for example `P02S03`,
   `P02A02`). Chapter ids are unique across the course.
5. Write `docs/course_outline.md`: the same plan for a human reviewer (one table per part: chapter,
   key idea, example, activity, sources; the part's strategy and why above its table), followed by
   the open questions.
6. Update `content/course.json`: `title`, `page_title`, `parts` (every part of the outline, label
   "Part N: short title" in the course language), and `attribution` (credit the author's material,
   for example the authors or institutions named in the sources). Do not touch `language`.
   Parts after part01 have no content yet: register them in `course.json` only when the factory
   builds them (keep only `part01` in `parts` for now).

Do not create or change chapters, scenes or activities in this step.
