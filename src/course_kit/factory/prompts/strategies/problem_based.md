### Pedagogical strategy of this part: `problem_based` (problem-based learning)

Set `"strategy": "problem_based"` at the top level of `content/<part>/lesson.json`. One realistic,
open problem drives the whole part; each chapter solves a piece of it:

- Part field `driving_problem` (required): the scenario, the driving question and a model answer
  shown at the end of the part (on the knowledge-check page, after the learner writes their own).
- Each chapter: **Problem** (`problem.statement`, the sub-problem met *before* the theory, with
  `prompts` such as "What do we know? What do we need to find out?"), **Learn** (the video gives
  what is needed), **Investigate** (the activity), **Solve** (a `solution` written answer with a
  model solution and criteria), optional **Reflect**.

```json
"driving_problem": {"scenario": "A water tank overflows twice a week ...",
                    "question": "How can we keep the level steady?",
                    "model_answer": "Model the tank, then ..."},
...
"problem": {"statement": "The level rises faster in the morning. Why?",
            "prompts": ["What do we know?", "What do we need to find out?"]},
"solution": {"prompt": "Propose an explanation and how to check it.", "model_answer": "...",
             "criteria": ["Uses the inflow data", "Proposes a test"]}
```

Every chapter needs `problem` and `solution`; the part needs `driving_problem`.
