# Optional classroom setup

Use the classroom extra of the kit on this branch. Leave the existing run(render_lab) call in anonymous courses. To enable account controls in a course entry point, import your existing activity renderer and call

```python
from course_kit.classroom.ui import classroom_hooks
from course_kit.registry import load_course
from course_kit.ui.app import run

run(render_lab, hooks=classroom_hooks(load_course()))
```

Set the following in local .streamlit/secrets.toml or the hosting provider's secret settings. Replace all examples. Register the exact callback URI in Google Cloud. Use HTTPS on a deployed host. See [Streamlit authentication](https://docs.streamlit.io/develop/api-reference/user/st.login).

```toml
[auth]
redirect_uri = "http://localhost:8501/oauth2callback"
cookie_secret = "replace-with-a-random-secret"
client_id = "replace-with-client-id"
client_secret = "replace-with-client-secret"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"

[classroom]
database_url = "/absolute/private/path/classroom.sqlite"

[[classroom.reviewers.example_course_id]]
issuer = "https://accounts.google.com"
subject = "replace-with-reviewer-subject"
```

Replace example_course_id with the course_id from content/course.json. Use paired issuer and subject claims for each reviewer. The teacher display mode has no authority over the database. Missing auth or classroom settings leave the default app available.

For hosted storage set database_url to the PostgreSQL connection URI in secret settings. Use a dedicated schema and a trusted server role. The app expects the table owner to access the tables when PostgreSQL row-level security is enabled. Keep the database outside the course checkout. Before using a new schema, back up existing data.

## Preview and initialize storage

In a trusted checkout, verify `.streamlit/secrets.toml` is ignored and untracked. Put the intended deployment settings there privately. Replace the sample address with the app being configured.

```sh
course-kit deploy database --classroom https://my-course.streamlit.app
```

Check the target in your private settings and review the pending versions. The preview checks required fields, the exact redirect URI, the course reviewer list and the schema ledger. It does not initialize tables or test a live login. To apply pending versions after a backup, run

```sh
course-kit deploy database --classroom https://my-course.streamlit.app --apply
```

Repeat the preview to verify the ledger is current. For local practice omit `--classroom URL` from both commands, use the localhost callback above and an absolute SQLite path outside the course. Hosted mode requires PostgreSQL. The CLI only uses local settings and does not upload them to Streamlit. Remove temporary local credentials when finished.

For applications with custom identity providers or configuration, the equivalent Python migration in the configured environment is

```python
import streamlit as st
from course_kit.classroom.service import Database

Database(st.secrets["classroom"]["database_url"]).migrate()
```

This applies versioned DDL in a single transaction and can be repeated. For rollback after a committed upgrade restore the backup to a separate database, verify its version with the previous kit, then point the app to the restored database. The kit tables use the kit_ prefix. Existing course-specific submission tables need a separate data migration.

## Submitting work

With classroom hooks installed and migrations applied, authenticated learners can select Submit in the editor. It captures the current text independently of Run and Check. Confirm saves exactly the previewed text. A new preview creates another attempt. Repeating the same confirmation cannot insert a duplicate. My submissions lists saved attempts and the question version.

For written responses, add content/submissions.json with a chapter map. Example:

```json
{
  "chapters": {
    "S01": {
      "prompt": "Explain how measurement noise affects the gain.",
      "criteria": ["Describe the change in gain", "Connect it to the updated estimate"]
    }
  }
}
```

Preview the response again after editing to replace an earlier preview. Only confirmed work persists across sessions.

## Review and progress

Run migrate() after upgrading. The instructor review page filters by student, cohort, question and pending feedback. Saving feedback appends a revision. The learner sees the full history. The course-wide CSV includes the latest grade and comment per attempt. Grades are free text unless an item has a rubric. Configure these optional policies under the same course ID used for reviewers.

```toml
[classroom.courses.example_course_id]
save_progress = true

[[classroom.courses.example_course_id.students]]
issuer = "https://accounts.google.com"
subject = "replace-with-learner-subject"
cohort = "2026"

[classroom.courses.example_course_id.rubrics]
"part01/S01/reflection" = ["Revise", "Meets criteria", "Exceeds criteria"]

[classroom.courses.example_course_id.deadlines]
"part01/S01/code/fit" = "2027-03-01T17:00:00+01:00"
```

Deadlines use the server clock at confirmation and require an explicit time zone. Previously saved confirmations remain safe to retry. Course progress stores chapter completion checkboxes for signed-in accounts. Anonymous courses and classrooms with save_progress disabled use session state.
