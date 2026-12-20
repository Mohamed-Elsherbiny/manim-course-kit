# Instructor pilot

Use five volunteers and the same permitted PDF. Give each a prepared machine and record setup separately. Keep observations and participant consent outside the repository. Use only synthetic classroom work. These are usability trials, not grades or evidence of student learning.

1. Ask the instructor to import the PDF, correct one scene, produce narration and open the output as a learner. Stop when the learner can open an exercise. Record active editing, waiting for renders and other elapsed time in non-overlapping seconds. Count unsuccessful attempts. Record any intervention as help.
2. After P0.3c passes, ask the same instructors to publish a test class independently, enroll a learner and return feedback. Confirm retrieval after signing back in. Stop if someone sees another learner’s data. A failed trial stays in the denominator.
3. For each task, keep one row per trial number 1 through 5 in a local CSV. Retain the first attempt for the baseline. Use a separate file for repeats. The synthetic rows below illustrate the format.

```csv
trial,task,setup_s,editing_s,render_s,other_s,assisted,completed
1,lesson,240,900,450,75,no,yes
1,classroom,120,600,0,180,yes,yes
```

Run `python scripts/pilot_report.py /path/to/private.csv` from the checkout. The report excludes setup time and requires four independent completions among five recorded attempts for each task. Only lesson creation has a 1,800-second limit. A missing trial leaves that task incomplete. Never commit the trial records.

Record the most frequent blocker separately, fix it and rerun that task. For the later authoring study, record correction effort, costs and independent quality scores on comparable six-chapter courses. See [evaluation design](PEDAGOGICAL_FOUNDATIONS.md).
