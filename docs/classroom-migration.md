# Reference course migration rehearsal

Use an isolated course checkout and a staging database. The legacy course can run while the rehearsal is in progress. Keep the prior app revision, lock file, secret settings and original database available throughout. Use synthetic learners for verification.

## Prepare a copy

1. Install the candidate kit with the classroom extra in the course environment. Keep render and narration groups available for local authors. Run course-kit validate and course-kit exercises check. Record the six chapter IDs, their cue counts and the baseline CSV counts.
2. Follow [classroom setup](classroom.md) to create the target schema. Map reviewer accounts to issuer and subject pairs in each course. Preserve the course ID. Keep the legacy reflection file in content/submissions.json.
3. In the copy, replace the custom submissions UI entry point with run(render_lab, hooks=classroom_hooks(load_course())). Keep the course's activity renderer. Remove the legacy install() call from this path. Use the [Cloud profile](streamlit-cloud.md) to verify runtime requirements. Compare any custom requirements before regenerating.
4. Point the source URI below at a read-only snapshot with the legacy submissions and feedback tables. Point the target URI at the separate migrated database. Supply connection strings through the environment.

```python
import os
from course_kit.classroom.migration import import_course
from course_kit.classroom.service import Database
from course_kit.registry import load_course

source = Database(os.environ["SNAPSHOT_DATABASE_URL"])
target = Database(os.environ["STAGING_DATABASE_URL"])
course = load_course().course_id
counts = import_course(source, target, course)
print(counts)
```

Compare counts to the snapshot before explicitly running `import_course(source, target, course, dry_run=False)`. Import requires an empty target course and rolls back on error. Use a fresh target for each rehearsal. Compare the exact code, answer text, activity versions, UTC timestamps, learner identity pairs and feedback for the synthetic records.

The new gradebook is a summary. Archive the original full export separately. The importer carries forward each original submission ID and the existing feedback comment, timestamp and reviewer string. Historical comments use the legacy reviewer namespace and an empty grade. Names, emails and unsaved browser drafts stay outside the new tables. The reflection item key uses part and chapter. Legacy question hashes remain as recorded.

## Verify and roll back

- Open all six chapters in staging. Start each lab and inspect the plot, play each video with captions and test teacher slides. Compare timestamps with the chapter timing file.
- Submit edited code after Check and a written response as learner A. Reload and restart staging. Confirm persistence. Verify learner B cannot see A's work and teacher mode alone grants no review privileges.
- As a reviewer, filter by question and learner. Save two revisions and verify both on A's account. Compare the gradebook with the source by owner and submission ID. Check missing fields described above explicitly.
- Rehearse rollback by restoring the prior app revision and its original settings against the preserved database copy. Repeat the two-account check. Before any eventual cutover, pause writes, take a final snapshot and repeat import into a clean target. Preserve any post-cutover writes for reconciliation before rolling back.

## Evidence from the 2026-12-16 rehearsal

The isolated source copy passed validation and six exercise checks. AppTest opened each chapter, ran its lab and found a Plotly chart. The six timing files matched the narration cue order with counts 9, 10, 10, 10, 10 and 10. All six WebVTT headers were present. The synthetic SQLite migration test covers an invalid timestamp rollback, read-only preview, code and reflection import, course isolation, feedback and repeat-import refusal.

Pending evidence includes actual hosted playback, Google login, hosted PostgreSQL migration, reviewer export comparison, restart and rollback. Record results here before marking 04.7 complete.

### Comparing submitted work

As an instructor, select **Export submitted work → Download submissions and feedback**. Compare the answer, submission ID and latest feedback for each synthetic attempt. Spreadsheet-sensitive values receive a leading apostrophe. Keep the CSV private and delete the test copy after verification. **Download all grades** retains the original columns and omits answers. Use database backups for full feedback history and rollback.
