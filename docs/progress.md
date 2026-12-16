# Development checkpoint

[Roadmap](../ROADMAP.md) · Working branch `development/roadmap-v04` · Baseline 0.3.0

## Resume here

Next **04.5**. Add reviewer views, versioned feedback and export, deadlines, cohorts and progress. Run the existing 04.4 tests on both adapters.

## History

- 2026-12-16 · 04.4 Added confirmed code and reflection snapshots, question hashes, retries and My submissions. Classroom, exercise and app tests passed (48 passed, 3 PostgreSQL socket skips). AppTest verified an edited reflection retained the preview on reload. Live browser editor and hosted account checks remain in 04.7.
- 2026-12-16 · 04.3 Implemented [classroom identity and storage](classroom.md). Ruff and the suite passed with two PostgreSQL socket tests skipped by sandbox. SQLite isolation, rollback and guest tests passed. PostgreSQL single-user SQL verified the schema and rollback. Linux CI includes pgserver. Live Google login, Supabase and legacy data migration remain unverified.
- 2026-12-16 · 04.2 implemented. [Deployment profile](streamlit-cloud.md) uses uv export with default groups excluded. The factory relies on default dev/render groups for uv run, so local defaults are preserved. Five deployment tests, Ruff and the full suite passed. A standalone Kalman pilot with kit 0.3.0 and a render default group passed prepare/check and started via AppTest in a clean Python 3.12 runtime without cairo, manim or torch. Hosted verification remains in 04.7.
- 2026-12-16 · 04.1 implemented on the PR branch. See [UI hooks](ui-hooks.md). Ruff, git diff --check and the full pytest suite passed on Python 3.12 with a temporary directory outside the checkout. Copier warned about the working tree. A temporary adapter using the reference submission modules rendered guest navigation, the editor component and written reflection in Streamlit AppTest on a fixture course. Full reference clone required authentication. Live login, browser submission and database checks remain in 04.3–04.7. No release or live migration.
- 2026-12-16 · Planning checkpoint. Compared the engine template with the RLS course. Prioritize UI extension points and runtime packaging. No milestone released.
