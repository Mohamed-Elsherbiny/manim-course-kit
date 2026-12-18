# Host several courses in one Streamlit app

Use a catalog for courses run by the same trusted teaching team. One Streamlit app shares its login, runtime dependencies and classroom database across the courses. Each course keeps its own content, media, reviewer grants and enrollment. Single-course apps can continue using their existing entry points.

## Assemble the repository

Place the course folders under a shared repository root, for example `courses/estimation` and `courses/control`. Each needs a unique, stable `course_id` in `content/course.json`. Check the IDs before importing any work. The example uses `estimation` and `control`. Part and chapter IDs may repeat.

Create `catalog.toml` in the repository root. The lab module must export `render_lab(activity_id)`. The example assumes template packages named `estimation_labs` and `control_labs` with relative imports under their respective src folders.

```toml
title = "Engineering courses"

[[courses]]
root = "courses/estimation"
labs = "courses.estimation.src.estimation_labs.ui.labs"
access = "guest"

[[courses]]
root = "courses/control"
labs = "courses.control.src.control_labs.ui.labs"
access = "enrolled"
```

Create one `streamlit_app.py` next to the manifest.

```python
from pathlib import Path
from course_kit.ui.catalog import run_manifest

run_manifest(Path(__file__).with_name("catalog.toml"))
```

Use one root environment containing this kit revision with the classroom extra and all runtime dependencies needed by the labs. If a lab uses absolute imports of its own package, install that uniquely named package in the shared environment and use its installed module name in `labs`. Use paths relative to the lab module or `project_root()` during rendering. Avoid changing the working directory or COURSE_ROOT. Keep credentials, private student data and submissions out of Git.

Run `uv run streamlit run streamlit_app.py` from the repository root. To add another course, add its files, runtime dependencies and a new manifest entry. Only accept manifests and lab code from trusted authors. All modules run in the same server process and are imported before enrollment checks. This setup cannot isolate untrusted Python code.

## Give access by course

| Access | Who can open the course |
| --- | --- |
| guest | Anyone who can reach the Streamlit app |
| signed_in | Any authenticated account on the configured provider |
| enrolled (default) | Listed students and reviewers for that course only |

Configure [classroom sign-in and storage](classroom.md) once in the app's private settings. Use a single callback for Google or the experimental email provider. Initialize the shared database once. The existing database CLI reads a single course ID, so run it in a member course with a matching reviewer and private settings or use the documented Python migration. Append the following to the shared settings with real verified identities.

```toml
[[classroom.courses.control.students]]
issuer = "https://accounts.google.com"
subject = "REPLACE_WITH_LEARNER_SUBJECT"
cohort = "Lab A"

[[classroom.reviewers.control]]
issuer = "https://accounts.google.com"
subject = "REPLACE_WITH_REVIEWER_SUBJECT"
```

An instructor in one course receives no automatic access to another. Access is checked on each render. Use **All courses** to return to the catalog. Switching clears unsaved work and resets navigation while retaining the login. Saved submissions, feedback and enabled progress remain in the database. Guest access does not override private Streamlit sharing. For restricted materials, keep the repository and asset hosting private too. Catalog access does not revoke copied media links.

## Deploy and rehearse

From the trusted catalog root, lock the shared environment with uv, then prepare and check the catalog. These commands import your lab modules and execute author exercise checks.

```sh
course-kit deploy prepare --catalog
course-kit deploy check --catalog
```

Preparation writes a managed root requirements.txt from uv.lock. Back up custom requirements first. Check each catalog folder into the shared repository, including runtime data, lab code, content and approved media. Use ordinary directories, not nested Git checkouts.

Deploy the root `streamlit_app.py` and shared runtime requirements on Python 3.12. The single-course Publish wizard prepares individual courses only. Check that the selected Git revision contains every course's media and captions. Do not deploy a member's cloud entry point as the catalog.

For subsequent updates run `course-kit deploy publish --catalog` on the connected branch. Review the [publication plan](streamlit-cloud.md#publish-updates-to-a-connected-branch) before using the printed command. The catalog check includes each course’s JSON content, src Python files, MP4s, captions and timing files. Review any extra lab resources separately.

On staging, open both courses using identical chapter IDs. Compare captions, video, lab controls and saved work. Switch between two students and a reviewer. Remove one enrollment, rerun and verify that course disappears. Test a restart before inviting learners. For rollback, retain the previous app revision, private configuration and compatible database backup.
