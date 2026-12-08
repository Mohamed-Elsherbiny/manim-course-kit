---
name: author-narration
description: "Write or edit chapter narration and lesson content (lesson.json, narration cue JSON, pronunciation rules) and regenerate the offline Kokoro voice track. Use when writing scripts, voice-over, captions, cues, predictions, reflections, glossary or knowledge-check questions, or when narration audio is stale."
---

# Author narration and lesson content

## Files

- `content/<part>/lesson.json`: part metadata, `chapters` (id, title, scene_class, objective,
  activity_id, target_duration_s, prediction {question, options, feedback}, reflection {question,
  options, correct, explanation}), `activities` (title, try_this, teacher_notes), `knowledge_check`
  {questions, closing_prompt}, `learning_outcomes`, `glossary`, `next_preview`,
  `teaching_sequence`, `media_edition`. Copy the structure of an existing part. Optional per
  chapter: `sources` (paths under `sources/`), `prerequisites` (earlier chapter ids), `experiments`.
  A part's `strategy` (default `pwer`) decides which other chapter fields are needed
  (`explanation`, `inquiry`, `conclusion`, `worked_example`, `practice`, `problem`, `solution`,
  `milestone`, `mastery`, part `driving_problem` or `project`): see `docs/pedagogical_strategies.md`.
- `content/<part>/narration/<chapter>.json`: `chapter_id`, `segments` [{cue "c01"…, beat, text}],
  `equations` (LaTeX shown in the app's Key equations tab), `labels` (on-screen words).
- `content/pronunciation.json`: spoken-only substitutions (`rules` for all cues, `cues` keyed
  `part/chapter/cue`). Captions always show the original text.

## Writing rules

- One cue = one animation beat; `beat` is a snake_case name of what is shown ("fit_time_curve").
- 6–10 cues per chapter, 15–45 words per cue, about 150 words per narrated minute
  (`target_duration_s` × 2.2 ≈ words for the silent reading estimate).
- Speakable prose only: write "tau times the rate of change of y", never symbols, LaTeX, `=`, `*`,
  brackets or markdown (the pipeline rejects `\ ^ _ { } $ = < > | * # [ ]`).
- Say what the viewer sees, in the order it appears. Define a term before using it. Keep claims
  within what the course shows; follow the wording rules of the part's specification.
- Predictions have no correct answer (they get `feedback`); reflections and knowledge-check
  questions have `correct` and an `explanation`. Written answers (`explanation`, `conclusion`,
  `solution`) need a model answer a learner can compare with in a minute, and two or three short
  `criteria`; practice and mastery questions are graded like reflections (practice adds a `hint`).
- Narration follows the strategy: in `inquiry` the video comes after the investigation and
  explains it; in `worked_examples` it introduces the method the worked example then details; in
  `problem_based` it gives what the chapter's problem needs.

## Regenerate audio and scripts

```powershell
uv run course-kit scripts --part <part>                       # readable *_script.md for review
uv run course-kit narrate lexicon                             # spoken text that differs; fails on unused rules
uv run course-kit narrate status --part <part>                # stale / missing cues
uv run --group narration course-kit narrate generate --part <part> --chapter <id> --dry-run
uv run --group narration course-kit narrate generate --part <part> --chapter <id>
uv run --group narration course-kit narrate preview --cues <chapter>/c01 <chapter>/c02   # listen + report
```

First run on a machine: `uv sync --group narration` and `uv run --group narration course-kit
narrate setup` (set `UV_NATIVE_TLS=1` behind a TLS-inspecting proxy; set `COURSE_TTS_MODEL_DIR`
to reuse an existing model download). Check the preview report for `espeak_fallback_words`,
words per minute (130–175) and clipping; fix mispronunciations in `pronunciation.json`.

Rendering a chapter with stale audio fails on purpose: re-render every chapter whose cues changed
(skill `render-and-package`). Never edit WAVs or the manifest by hand. An instructor recording
saved as `assets/audio/<part>/<chapter>_<cue>.wav` replaces the synthesized cue and is kept.
