# Optional classroom setup

## Publish my course

After generation choose **Publish my course → Classroom**. For an existing course open **Share → Classroom** with editing enabled.

1. Expand **Set up my classroom**. Review the files and approve preparation. Enter the planned Streamlit URL.
2. Follow the Supabase link to create or select a project. Decide on Google or email codes and use the provided settings template. Keep the completed file private. If needed, initialize Git before checking storage. Preview pending changes, confirm the target and backup, then apply. Run the optional rollback test to verify writes without keeping synthetic work.
3. Preview cloud files and approve writing them. The initial local Git check can still report a missing commit. For a standard narrated Quick lesson proceed to the first upload below.
4. Sign in to GitHub in your local Git client. Create an empty repository and enter owner/name. Review every file including solutions before approving upload. This creates a separate main branch in the empty remote and leaves local history unchanged. Clone that repository for subsequent updates. The first upload supports one standard Quick lesson with bundled video under 100 MB. Keep restricted material private.
5. Paste the generated GitHub file URL into Community Cloud, select Python 3.12 and enter private settings in Secrets before deploying. Test the live link with separate accounts and mark only checks you performed. A current schema and successful upload alone cannot prove hosted access.

## Start with a Quick course

Use the source launcher or add `--extra classroom` to the Studio launch command before `course-kit`. Generate the robot example and expand **Set up my classroom**. For an older standard Quick lesson, enable editing and open **Share → Classroom**.

1. Select **Start local SQLite rehearsal**. Use fictional answers only. Submit as Student A, check Student B, then switch to Teacher to return feedback or download the gradebook. Switch back to Student A. These roles simulate a class inside Studio. Anyone using this session can switch roles. The database stays under `~/.local/share/course-kit/rehearsals` and is separate from hosted work.
2. Review and approve the online project files. Git, uv and internet access are required. The written reflection collects reasoning separately from the practice quiz. The static ZIP never collects submissions.
3. Open the course, enable editing and choose **Share → Classroom**. Enter the planned app URL. Preview and approve the cloud files. Follow the [deployment guide](streamlit-cloud.md) to prepare a Git repository and configure private settings below. Keep the settings untracked and ignored.
4. Choose **Check database connection and pending changes**. Verify the target privately and back up existing data before approving any changes. Configure hosting secrets separately. Test sign-in, submission, feedback, playback and restart on staging before sharing the link. A current schema alone does not verify access.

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

## Experimental Supabase email codes

Use this option on a staging copy with synthetic users first. It removes the Google client setup for a new classroom. Existing OIDC classrooms keep their current behavior unless you explicitly add the email configuration.

1. In Studio choose **Publish → Classroom → Use Supabase email codes** or run `course-kit deploy guide --classroom https://my-course.streamlit.app --email-codes`.
2. In [Supabase Auth](https://supabase.com/docs/guides/auth/auth-email-passwordless), enable email sign-in and include `{{ .Token }}` in the Magic Link template. Configure [SMTP](https://supabase.com/docs/guides/auth/auth-smtp) and rate limits for the class. Disable public signup for invitation-only projects. Provision the intended test accounts in advance. Anyone with a confirmed email account in this project can act as a learner. Use a dedicated project when the roster needs to be restricted.
3. Put the generated classroom block in private settings. Replace both project references with the same 20-character project ref. Use an `sb_publishable_` key, never a secret or service-role key. Set the reviewer subject to the Supabase Auth user ID, not an email address. Configure PostgreSQL separately using the private database URI and run the preview above. Email mode takes precedence over any Google configuration.
4. Sign in with two learners and a separate reviewer. Verify incorrect and expired codes, actual email delivery, learner isolation, saved work after sign-out and reviewer privileges. Sign-in clears unsaved session state. The server checks the current user on each rerun, retains no refresh token and requires another code after session expiry. Local logout clears session state even if the provider is unavailable.

Switching providers changes identity keys. Existing Google records remain under their original issuer and subject. Do not switch a live course until a verified mapping and rollback have been rehearsed on a copy. Never merge accounts solely by matching email addresses. To restore Google sign-in remove the email_codes table and restore the prior OIDC settings.
