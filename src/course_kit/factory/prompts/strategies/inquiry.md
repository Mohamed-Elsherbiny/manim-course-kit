### Pedagogical strategy of this part: `inquiry` (inquiry-based learning)

Set `"strategy": "inquiry"` at the top level of `content/<part>/lesson.json`. Learners investigate
before they are told:

1. **Ask**: an `inquiry.question` the chapter answers, and a hypothesis chosen in `prediction`.
2. **Investigate**: the activity comes *before* the video; `inquiry.evidence_prompt` tells the
   learner what to record (shown as a notes box). Design the activity so the evidence is visible.
3. **Compare with the explanation**: the video explains the mechanism; narration refers back to
   what the learner could observe in the activity.
4. **Conclude**: a `conclusion` written answer with a model conclusion and self-check criteria.
5. Optional **Reflect**: a graded `reflection` question.

Chapter fields (`inquiry`, `prediction` and `conclusion` are required):

```json
"inquiry": {"question": "What decides how fast the tank fills?",
            "evidence_prompt": "Record the time to reach half the final level for three inflows."},
"prediction": {"question": "Which hypothesis do you want to test?", "options": ["...", "..."],
               "feedback": "Test it in the investigation."},
"conclusion": {"prompt": "What do you conclude, and which evidence supports it?",
               "model_answer": "...", "criteria": ["States the relation", "Cites the measured times"]}
```
