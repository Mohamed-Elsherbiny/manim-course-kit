# Development checkpoint

[Roadmap](../ROADMAP.md) · Working branch `development/roadmap-v04` · Baseline 0.3.0

## Resume here

**04.7 in progress**. Follow the [migration rehearsal](classroom-migration.md). Obtain the staging URL and test sessions for two learners and a reviewer. Verify hosted playback, PostgreSQL, exact post-Check text, review, CSV comparison, restart and rollback on the copy. Check Linux CI for the socket tests. Record results before checking off 04.7. Then begin 05.1 with the storyboard schema and compatibility tests. No production migration or release has taken place.

## History

- 2026-12-16 · 04.7 local rehearsal. Six validated chapters, six passing exercise checks, six interactive lab runs, 59 matching cue IDs and six VTT headers. Added a transactional legacy importer with synthetic migration tests. Full suite including importer 311 passed, four PostgreSQL socket tests skipped, ten Copier warnings. Ruff, formatting and lock checks passed. Hosted URL absent from the deployment guide. GitHub binary download failed for the first MP4.
- 2026-12-16 · 04.6 Added [offline Canva PNG import](canva.md). The Kalman pilot rendered through the importer in 30.733 s of video with four cues. The planner detected one affected chapter after a manifest edit. Tests verified same-file reuse, selective replacement, invalid PNGs and corruption.
- 2026-12-16 · 04.5 Added instructor filters, feedback revisions, gradebook, cohorts, deadlines, rubrics and opt-in completion persistence. Classroom and shell tests passed (42 passed, 4 socket skips). AppTest verified feedback and completion across sessions. Apply database migrations before using this revision.
- 2026-12-16 · 04.4 Added confirmed code and reflection snapshots, question hashes, retries and My submissions. Classroom, exercise and app tests passed (48 passed, 3 PostgreSQL socket skips). AppTest verified an edited reflection retained the preview on reload. Live browser editor and hosted account checks remain in 04.7.
- 2026-12-16 · 04.3 Implemented [classroom identity and storage](classroom.md). Ruff and the suite passed with two PostgreSQL socket tests skipped by sandbox. SQLite isolation, rollback and guest tests passed. PostgreSQL single-user SQL verified the schema and rollback. Linux CI includes pgserver. Live Google login, Supabase and legacy data migration remain unverified.
- 2026-12-16 · 04.2 implemented. [Deployment profile](streamlit-cloud.md) uses uv export with default groups excluded. The factory relies on default dev/render groups for uv run, so local defaults are preserved. Five deployment tests, Ruff and the full suite passed. A standalone Kalman pilot with kit 0.3.0 and a render default group passed prepare/check and started via AppTest in a clean Python 3.12 runtime without cairo, manim or torch. Hosted verification remains in 04.7.
- 2026-12-16 · 04.1 implemented on the PR branch. See [UI hooks](ui-hooks.md). Ruff, git diff --check and the full pytest suite passed on Python 3.12 with a temporary directory outside the checkout. Copier warned about the working tree. A temporary adapter using the reference submission modules rendered guest navigation, the editor component and written reflection in Streamlit AppTest on a fixture course. Full reference clone required authentication. Live login, browser submission and database checks remain in 04.3–04.7. No release or live migration.
- 2026-12-16 · Planning checkpoint. Compared the engine template with the RLS course. Prioritize UI extension points and runtime packaging. No milestone released.
