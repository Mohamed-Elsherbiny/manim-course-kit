# Development checkpoint

[Roadmap](../ROADMAP.md) · Working branch `development/roadmap-v04` · Baseline 0.3.0

## Resume here

Next **04.3**. Start with provider-independent identities keyed by issuer and subject, course-scoped reviewer policy and tests for guests, two students and a reviewer. Then implement opt-in OIDC and storage adapters with migration tests. Read [PR #1](https://github.com/Mohamed-Elsherbiny/manim-course-kit/pull/1) and the [roadmap](../ROADMAP.md). Use the authorized GitHub connector for reference submissions/service.py and store.py. Never copy credentials or real learner records.

## History

- 2026-12-16 · 04.2 implemented. [Deployment profile](streamlit-cloud.md) uses uv export with default groups excluded. The factory relies on default dev/render groups for uv run, so local defaults are preserved. Five deployment tests, Ruff and the full suite passed. A standalone Kalman pilot with kit 0.3.0 and a render default group passed prepare/check and started via AppTest in a clean Python 3.12 runtime without cairo, manim or torch. Hosted verification remains in 04.7.
- 2026-12-16 · 04.1 implemented on the PR branch. See [UI hooks](ui-hooks.md). Ruff, git diff --check and the full pytest suite passed on Python 3.12 with a temporary directory outside the checkout. Copier warned about the working tree. A temporary adapter using the reference submission modules rendered guest navigation, the editor component and written reflection in Streamlit AppTest on a fixture course. Full reference clone required authentication. Live login, browser submission and database checks remain in 04.3–04.7. No release or live migration.
- 2026-12-16 · Planning checkpoint. Compared the engine template with the RLS course. Prioritize UI extension points and runtime packaging. No milestone released.
