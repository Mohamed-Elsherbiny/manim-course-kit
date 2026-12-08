# Pedagogical strategies

Each part chooses how its chapter pages teach with `"strategy"` at the top level of
`content/<part>/lesson.json` (absent = `pwer`). Every chapter still has one narrated video and one
activity; the strategy decides the steps around them and the extra fields `course-kit validate`
requires. Learner answers stay in the browser session (no grading service, nothing stored).

| `strategy` | Chapter steps (optional in brackets) | Required fields |
|---|---|---|
| `pwer` (default) | Predict → Watch → Explore → Reflect | chapter `prediction`, `reflection` |
| `poe` | Predict → Observe (video) → Test it (activity) → Explain → [Reflect] | `prediction`, `explanation` |
| `inquiry` | Ask (question + hypothesis) → Investigate (activity) → Compare (video) → Conclude → [Reflect] | `inquiry`, `prediction`, `conclusion` |
| `worked_examples` | Watch → Study the worked example → Practice → Apply (activity) → [Reflect] | `worked_example`, `practice` |
| `problem_based` | Problem → Learn (video) → Investigate (activity) → Solve → [Reflect] | `problem`, `solution`; part `driving_problem` |
| `project_based` | Watch → Explore → Project milestone → [Reflect]; a Project page after the chapters | `milestone`; part `project` |
| `mastery` | [Predict] → Watch → Explore → Mastery check; later chapters unlock when mastered | `mastery` |

Any strategy can also give a chapter coding `exercises`: a **Code it** step after the activity
(see below).

## Field shapes

- Written answer (`explanation`, `conclusion`, `solution`): `{prompt, model_answer, criteria?}`.
  The learner writes first, then reveals the model answer and checks the `criteria`.
- `inquiry`: `{question, evidence_prompt?}`; the hypothesis is the chapter's `prediction`.
- `worked_example`: `{problem, steps: [{title?, work, why?}] (at least 2), answer}`; steps are
  revealed one at a time; `work` may use `$...$` math.
- `practice`: graded questions `{question, options, correct, explanation, hint?}` (at least 1).
- `problem`: `{statement, prompts?}`; part `driving_problem`: `{scenario, question, model_answer}`
  (the learner answers the driving question on the knowledge-check page).
- `milestone`: `{task, checklist (at least 1), deliverable?}`; part `project`: `{title, brief,
  deliverable, rubric: [{criterion, description}]}`.
- `mastery`: `{threshold? (0 < t ≤ 1, default 0.8), questions (at least 2 graded), remediation}`;
  teacher mode opens the locks.

## Coding exercises (every strategy)

`exercises`: `[{id, title, prompt, starter, solution, tests, hints?, data?, packages?}]`. The
learner edits `starter` in the browser, runs it (output and Matplotlib figures are shown) and
checks it: `tests` defines `test_*` functions whose `assert` messages are the feedback. The
solution unlocks after the first check (teacher mode shows it at once), and the exercises download
as a Jupyter notebook. Code runs in the learner's browser with Pyodide (standard library, NumPy,
SciPy, Matplotlib, pandas; extra pure-Python packages in `packages`); `data` lists small files
under `data/` that the code opens by name. `uv run course-kit exercises check` proves that every
solution passes and every starter fails; `course-kit exercises notebooks` writes the notebooks.
The skill `build-exercise` has the rules.

## Example (worked examples)

```json
"worked_example": {"problem": "A unit step moves the output from 0 to 2 ...",
                   "steps": [{"title": "Final value", "work": "$K = 2 / 1 = 2$", "why": "..."},
                             {"title": "63 % point", "work": "$\\tau = 1.5$ s", "why": "..."}],
                   "answer": "K = 2 and tau = 1.5 s"},
"practice": [{"question": "A step of 2 moves the output to 6. What is K?", "options": ["3", "6"],
              "correct": 0, "explanation": "K = 6 / 2.", "hint": "Use the first step."}]
```

Switching a part's strategy: add the new fields to every chapter first (Course Studio's
"Convert this part to a strategy" prepares them as a reviewable change), then change `strategy`.
`course-kit validate` lists what is still missing.
