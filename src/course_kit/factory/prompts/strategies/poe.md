### Pedagogical strategy of this part: `poe` (Predict → Observe → Explain)

Set `"strategy": "poe"` at the top level of `content/<part>/lesson.json`. Each chapter confronts a
prediction with evidence, then asks the learner to explain the gap in their own words:

1. **Predict**: a `prediction` question whose tempting option matches a common misconception.
2. **Observe**: the video shows what actually happens (narration describes the observation before
   the theory; it should not give the explanation away in the first cues).
3. **Test it**: the activity lets the learner reproduce the observation and vary the conditions.
4. **Explain**: an `explanation` written answer: the learner explains why their prediction held or
   not, then compares with a model explanation and self-checks against short criteria.
5. Optional **Reflect**: a graded `reflection` question.

Chapter fields (`prediction` and `explanation` are required):

```json
"prediction": {"question": "...", "options": ["...", "..."], "feedback": "Check your guess in the video."},
"explanation": {"prompt": "Explain in two or three sentences why the response slowed down.",
                "model_answer": "A larger time constant means ...",
                "criteria": ["Names the time constant", "Links it to the speed of the response"]}
```
