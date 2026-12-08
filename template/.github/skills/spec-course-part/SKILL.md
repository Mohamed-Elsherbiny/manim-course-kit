---
name: spec-course-part
description: "Write the specification document for a new course part before any implementation: learning outcomes, source relationship, wording rules, chapter list, activities, numerical conventions, data contracts, media design, knowledge check and acceptance checks. Use when planning a new part, chapter set or major content change."
---

# Specify a course part

Create `docs/<part>_specification.md`. It is the contract that content, code, videos and tests
are checked against, so it must be concrete (numbers, seeds, file names), not aspirational.
Ask the user for the audience, prerequisites, source material and the subject's pitfalls if they
are not clear.

## Sections

1. **Purpose and learning outcomes**: about ten outcomes, each observable ("explain", "distinguish",
   "use ... as evidence"), each taught by at least one chapter and checked by at least one question.
2. **Relationship to the source material**: what is adapted, what is original, attribution text
   for `content/course.json` (`attribution`). Never copy text, figures or scripts.
3. **Architecture**: new core modules, the per-part glue module, scenes module, labs module, data
   script, tests. State which existing modules are reused unchanged.
4. **Scientific wording requirements**: terms that must be used precisely and claims that must
   not be made (for example "evaluations, not iterations", "not R²"). These become instruction
   rules in `.github/instructions/<part>.instructions.md` with an `applyTo` glob for the part's files.
5. **Chapters** (about nine): id, title, scene class, objective, target duration (90–150 s),
   beat outline (one line per cue), paired activity, and the content of each step of the part's
   pedagogical strategy (`docs/pedagogical_strategies.md`): by default a prediction question and
   a reflection question with the answer; otherwise for example the worked example and practice
   questions, the problem and model solution, the milestone, or the mastery questions and
   remediation. State the strategy and why it fits the part at the top of this section.
6. **Activities** (about seven): id, title, controls with defaults and ranges, what is computed,
   what is plotted, explicit fit/train buttons, invalidation rules, teacher view, `try_this` prompts,
   expected default results.
7. **Conventions**: units, sampling, timing, random seeds per record role (training, validation,
   final test), noise levels, scoring windows.
8. **Models and algorithms**: equations, parameter bounds, solver settings, what estimators may read
   (training data only; never validation data, clean signals or true coefficients).
9. **Expected qualitative results**: what learners should see with default settings.
10. **Data and result contracts**: CSV headers for learner and teacher files, JSON metadata fields,
    derived-result files, manifest with config and data fingerprints.
11. **Visual and media design**: color meaning per Okabe-Ito accent, layout, what must be labelled
    besides color, caption-safe area.
12. **Knowledge check**: 8–12 questions with options, answer and explanation; closing prompt with
    two `___` blanks.
13. **Acceptance checks**: the tests that will prove each requirement.

Keep the document in plain Markdown with numbered sections. After the user approves it, continue
with skill `add-course-part`.
