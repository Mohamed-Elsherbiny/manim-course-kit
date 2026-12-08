### Pedagogical strategy of this part: `pwer` (Predict → Watch → Explore → Reflect)

The default lesson shell. Every chapter page shows: a **prediction** question (no correct answer,
the learner commits to an expectation), the narrated **video**, the interactive **activity**, then a
graded **reflection** question.

Chapter fields in `lesson.json` (required):

```json
"prediction": {"question": "If the time constant doubles, what happens?",
               "options": ["It rises twice as slowly", "It ends twice as high", "Nothing changes"],
               "feedback": "Keep your answer in mind and check it in the video and the activity."},
"reflection": {"question": "Which coefficient sets the final value?",
               "options": ["The time constant", "The gain", "Neither"],
               "correct": 1, "explanation": "After a unit step the output settles at the gain."}
```

Do not set `"strategy"` in lesson.json (the default) and do not add other strategy fields.
