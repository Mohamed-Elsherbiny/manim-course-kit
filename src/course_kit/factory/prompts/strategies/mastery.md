### Pedagogical strategy of this part: `mastery` (mastery learning)

Set `"strategy": "mastery"` at the top level of `content/<part>/lesson.json`. Learners must master
each chapter before the next one unlocks (teacher mode opens everything):

1. Optional **Predict**: a `prediction` question.
2. **Watch** and **Explore** as usual.
3. **Mastery check**: `mastery.questions` (at least two graded questions, ideally four to six,
   each testing the chapter objective in a different way), a pass mark `threshold` (default 0.8)
   and a `remediation` text telling the learner what to revisit (cue, activity setting or worked
   idea) before retrying.

Order the chapters so each builds on mastered prerequisites; keep each chapter focused on one
objective that the check can measure.

```json
"mastery": {"threshold": 0.8,
            "questions": [{"question": "...", "options": ["...", "..."], "correct": 0, "explanation": "..."},
                          {"question": "...", "options": ["...", "..."], "correct": 1, "explanation": "..."}],
            "remediation": "Replay the second half of the video and redo the activity with tau = 3 s."}
```

Every chapter needs `mastery`.
