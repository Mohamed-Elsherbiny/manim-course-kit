### Pedagogical strategy of this part: `worked_examples` (worked examples, then independent practice)

Set `"strategy": "worked_examples"` at the top level of `content/<part>/lesson.json`. Each chapter
models a method, then fades the support:

1. **Watch**: the video introduces the method on a simple case.
2. **Study the worked example**: `worked_example` is a complete solution revealed one step at a
   time; every step has the `work` (what is done, Markdown with `$...$` math allowed) and `why`
   (the reason), so learners study the reasoning, not only the result.
3. **Practice**: `practice` questions of the same kind, graded, each with a `hint` that points to
   the matching step of the example (the first one close to the example, later ones further away).
4. **Apply**: the activity uses the method on live data.
5. Optional **Reflect**: a graded `reflection` question.

Chapter fields (`worked_example` with at least two steps and at least one `practice` question):

```json
"worked_example": {"problem": "Estimate the gain from this step response ...",
                   "steps": [{"title": "Read the final value", "work": "$y_\\infty = 4$", "why": "..."},
                             {"title": "Divide by the step size", "work": "$K = 4 / 2 = 2$", "why": "..."}],
                   "answer": "$K = 2$"},
"practice": [{"question": "...", "options": ["...", "..."], "correct": 0, "explanation": "...",
              "hint": "Use step 2 of the example."}]
```
