# Two lessons to try before rendering

Use **Resume a downloaded lesson script** in Guided Studio with one JSON lesson at a time. Review both scripts before building media. The two outputs are independent courses. The metadata in tasks.json stays outside the course schema.

| Lesson | Prediction | Experiment | Transfer check |
| --- | --- | --- | --- |
| [Motor gain](gain.json) | Estimate rpm per volt | Change the initial offset, then introduce drift | Estimate gain from new plateaus |
| [Robot position](variance.json) | Predict the first correction | Vary assumed variance with the same reading | Reverse the relative uncertainty |

From a checkout with the factory dependencies, use an empty output folder.

```sh
course-kit lesson create examples/learning_cards/gain.json --output pilot
course-kit lesson create examples/learning_cards/variance.json --output pilot
```

Open [Practice.ipynb](Practice.ipynb) locally with Python 3. No network, instructor account or third-party package is needed for the calculations. Make a prediction before running each cell. The notebook keeps answers in the kernel. Clear outputs before sharing. Students may skip prompts and revisit the theory.

## Instructor notes

After students commit to an answer, ask for a counterexample. A drifting baseline can bias the motor estimate. An overconfident filter can track a bad measurement closely. Have learners explain their result before showing the worked example. The transfer answers are 20 rpm per volt and 13 metres. Award one point for a correct calculation and one independently for the causal explanation. Record missing responses as missing.

Use [tasks.json](tasks.json) to select a follow-up when you see a matching misconception. Check the student's explanation before inferring why an answer was wrong. Ask a new question after practice. Keep the exercise optional and ungraded during review.

These are draft synthetic examples created with AI assistance. No third-party recordings, artwork or learner data are bundled. Before classroom use, review the numerical assumptions, teaching prompts and reuse permissions. Record reviewers and revision separately. No learning outcomes have been measured.
