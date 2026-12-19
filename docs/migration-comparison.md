# Compare a migration before switching classrooms

Use a private working directory outside the repository. Prepare two frozen directories named before and after. Never point the checker at a live database. For each directory include the following files.

- Put the matching course checkout including media under `course/`.
- Create a standalone SQLite backup named `classroom.sqlite` with the [recovery procedure](release.md). Do not copy a live SQLite file. The tool rejects companion WAL and journal files.
- Export the full teacher gradebook for the course as `gradebook.csv`. Use the same answer visibility option on both sides. Retain the course ID.

From the Course Kit checkout run the comparison against those directories.

```sh
uv run python scripts/compare_migration.py /private/before /private/after --chapters 6
```

Exit 0 means the inventoried fields match. Exit 1 lists changed categories. Exit 2 means invalid inputs. Inspect differences privately. Empty snapshots can agree, so verify known synthetic submissions, feedback and progress before relying on the result. The checker compares chapter order, exact MP4, VTT and timing bytes, course-scoped work, feedback history, completion and CSV values. A re-render can legitimately change hashes. CSV order is ignored. Learner records remain in process memory.

For a reproducible synthetic run use `uv run pytest tests/test_compare_migration.py`. The two-chapter fixture checks equality and rejects a six-chapter expectation. Deliberate mutations check failure reporting. This does not certify PostgreSQL, custom submission schemas, playback, permissions or a hosted deployment.

## Rollback rehearsal

Keep the previous code revision, dependency lock, media and database snapshot together. If comparison fails, stop the switch. Restore the earlier backup to a separate file, launch the matching revision against that copy, export a fresh gradebook and compare it with the original. Check guest playback, access separation, submission retrieval and feedback after restart. Record revision identifiers, counts, exit codes and first failure only. Reconcile any writes since the backup before considering a real rollback.
