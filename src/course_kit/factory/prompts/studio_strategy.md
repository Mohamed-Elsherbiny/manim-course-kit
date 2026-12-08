## Task: convert $part_id ($part_title) from $from_strategy to $to_strategy

This folder is a private copy of the course: your changes are reviewed by the author (as a diff,
with the validation and test results) before anything reaches the course.

Convert the part's chapters ($chapters) to the pedagogical strategy described below:

1. Set `"strategy": "$strategy_id"` at the top level of `content/$part_id/lesson.json`.
2. Add, for every chapter, the fields the strategy needs, written from the chapter's objective,
   narration (`content/$part_id/narration/*.json`), activity (`try_this`, `teacher_notes`) and
   existing questions. Reuse what fits (a prediction can become a hypothesis, a reflection a
   mastery question); keep every chapter id, activity id and cue unchanged.
3. Add the part-level fields the strategy needs (`driving_problem`, `project`) when it needs them.
4. Remove fields only if the author asks; fields the strategy does not use are ignored by the app.
5. Do not change narration text, scenes or code unless the author's notes ask for it (videos are
   regenerated separately); `course-kit validate` must report no new problem.

Author's notes: $request

Current validation problems of the course:

$diagnostics

Change only these places: $scope.

$strategy_guide
