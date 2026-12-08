# ADR 0009: Pedagogical strategies as data, rendered by reusable chapter steps

Status: accepted (awaiting review) · 2026-12-07

## Context

Every chapter page followed one hard-coded shell, Predict → Watch → Explore → Reflect (`pwer`). The
content contract already had an extension point for this: a part's `strategy`, where only `pwer`
was valid. Authors asked for six more approaches:

- Predict–Observe–Explain;
- problem-based learning;
- inquiry-based learning;
- worked examples followed by independent practice;
- project-based learning;
- mastery learning.

Existing courses (sysID_course, kalman_course, demo_course) must not change: same loaded specs,
same scripts, same app, same validation output.

## Decision

1. **The strategy stays per part.** There is no per-chapter override: a part teaches in one rhythm,
   learners and teachers see one rhythm, and the outline, specification and wrap-up of the factory
   reason about a part as a whole. Courses that want two rhythms use two parts.

2. **A strategy is data.**
   - `content_schema.STRATEGY_SPECS` maps each id to a `Strategy`: its name, an ordered list of
     `Step(renderer, label, fields, optional)`, its required part fields, and `gated` for mastery.
   - `STRATEGIES` remains the tuple of ids.
   - A step's renderer draws it. The same `watch`, `explore` and written-answer renderers serve
     several strategies under different labels (*Observe*, *Investigate*, *Compare*, *Learn*;
     *Explain*, *Conclude*, *Solve*).
   - An optional step appears only when the chapter sets its field. An optional `reflection` adds
     a final graded question to any strategy.

3. **The new content is new optional fields with one shared shape for written answers.**
   - Chapter: `explanation`, `conclusion` and `solution` are `{prompt, model_answer, criteria?}`.
     The other chapter fields are `inquiry`, `worked_example`, `practice`, `problem`, `milestone`
     and `mastery`.
   - Part: `driving_problem` and `project`.
   - They are new trailing dataclass fields with empty defaults on `ChapterSpec`, `PartSpec`,
     `LessonInfo` and `PartInfo`.
   - A new `required` value, `"strategy"`, documents that the strategies named in the notes require
     a field. `validate` reports each missing field at field level and checks the shape of every
     strategy field that is set.

4. **`pwer` is invariant.**
   - `prediction` and `reflection` stay required at load for `pwer` and for unknown strategies, as
     before. Other strategies load them as `{}`.
   - The readable script prints a section only for a field that is set, so `pwer` scripts are
     byte-identical, and the downstream gate compares them.
   - The four original steps keep their rendering and their app texts. The new generic titles
     (`step_title`, `step_name_*`) produce the same strings.
   - The progress summary and the instructor guide keep their `pwer` lines and order.

5. **Written answers are self-checked, in the session.** The learner writes first. "Show the model
   answer" is disabled while the text is empty. The learner then compares with the model answer,
   ticks the criteria and rates the answer (close / partly / not yet). There is no AI grading, no
   storage, and no network call from the learner app.

6. **Mastery locks pages in the session; it is not access control.**
   - Later chapters, the Project page and the knowledge check show a lock message and a button to
     the first chapter not yet mastered.
   - The Next button and the completion checkbox are disabled until the chapter's check reaches its
     `threshold` (default 0.8).
   - Failing shows the remediation and "Try again".
   - Teacher mode opens every lock, with a note. Session reset clears the mastered flag with the
     chapter's answers.

7. **Project-based parts get a Project page** after the chapters. It shows the brief, the
   deliverable, milestone progress (from the chapter checklists), a rubric self-assessment and
   notes, with a download. Problem-based parts show the driving question on the overview and on
   every chapter, and the learner answers it on the knowledge-check page.

8. **Authoring follows the same rules as other edits.**
   - `EDITABLE` gains the strategy fields and the part's `strategy`, `driving_problem` and
     `project`.
   - Switching `strategy` is an ordinary field proposal, blocked while it would introduce missing
     fields. Authors add the fields first, or use the Studio Assistant's "Convert this part to a
     strategy" (`agent_strategy`). That operation is an agent run in a worktree, limited to
     `content/<part>/` and `docs/`, and its change set is reviewed and approved by digest
     (ADR 0006).

9. **Generation follows the strategy.**
   - `course-kit new --strategy ID|auto` stores the choice in the factory config. `auto` lets the
     outline choose per part, recorded as `strategy` and `strategy_reason` in
     `docs/course_outline.json`, which `validate_outline` checks.
   - The specification, chapter and wrap-up prompts include the part's guide
     (`factory/prompts/strategies/<id>.md`).
   - The Copier template asks for the first part's strategy. The default output is byte-identical,
     and generated courses describe the strategies in `docs/pedagogical_strategies.md`.

## Consequences

- `SCHEMA_VERSION` stays 1 because only optional fields were added. A course using a new strategy
  needs an engine that supports it; older engines report the strategy as unsupported.
- The package version is not bumped in this change. Render inputs record the engine version, and
  the three courses lock `course-kit 0.2.0`. Bumping is a release step that needs their locks
  refreshed together.
- Activities still pair one-to-one with chapters and every strategy keeps one video per chapter,
  so media building, freshness and the build planner are unchanged.
- New strategies are added by extending `STRATEGY_SPECS`, adding renderers and app texts in both
  languages if a new step kind is needed, and adding a prompt guide.
- Out of scope: per-chapter strategies, AI grading, persistence of answers or mastery across
  sessions (an LMS concern, Phase 9), adaptive question pools.
