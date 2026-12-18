# Predictions and feedback

Add a public file at `content/part01/checkpoints/S01.json` keyed by narration cue ID. Use only material authorized for every viewer of this lesson. The player pauses at the start of a matching timed cue. Use Tab to move between Hint and Resume and Enter to activate either. Seeking beyond a cue skips it. Seeking back re-arms it. Teacher mode retains its own slides. Omit the file to keep the standard player.

```json
{"update":{"prompt":"Which direction will the estimate move?","hint":"Compare measurement and prediction.","note":"The gain weights the residual.","parameters":"R = 4 m²"}}
```

Search returns exact case-insensitive passages with chapter and measured time. Without timing it says untimed. It reads only narration, note and parameters. Never put keys or teacher notes in public content. No learner query goes to a model.

For numerical answers, pass a trusted item-to-function mapping in `classroom_hooks(course, suggestions=...)`. Each function accepts the stored answer as text and returns a short advisory message for the reviewer. Parse bounded numeric data only. Never run learner code.

```python
import json
from course_kit.classroom.assessment import scientific


def check_position(answer):
    if len(answer) > 500:
        raise ValueError("Manual review needed")
    score, ok = scientific("rmse", json.loads(answer), 0.1, lambda: [1.0, 2.0])
    return f"RMSE {score:.3g} m, within tolerance {ok}"
```

RMSE and maximum absolute innovation accept equality. Use a trusted reference function for the true trajectory or predicted observations. Stability checks discrete spectral radius strictly below the limit. Covariance tests symmetry and positive semidefiniteness within tolerance. The reviewer confirms a grade manually. Include reasons for overrides in feedback. Revisions append reviewer identity and time. Suggestions are transient.

The instructor table counts persisted completed chapters, submissions and submissions without feedback. Each distinct hashtag in the latest comment counts once per submission. Use public tags such as #units. Export the gradebook before the course retention deadline. Limit downloads to instructors and remove copies at expiry. The course owner sets the deadline and runs deletion in a database transaction, filtering kit_feedback, kit_work and kit_progress by course, issuer and subject in that order. Verify row counts before committing. Apply the same retention schedule to backups. Remove cohort and reviewer grants separately.
