# Publish a course on Streamlit Community Cloud

| What learners need | What the instructor sets up |
| --- | --- |
| Watch videos, read captions, try labs and practice exercises | GitHub and Streamlit. The default course needs no database or Google OAuth client. |
| Save submissions, receive feedback and use the gradebook | The same deployment plus [classroom hooks, sign-in and PostgreSQL](classroom.md). Supabase is one PostgreSQL option. |

Streamlit sharing controls who can open the site. Classroom sign-in identifies learners inside it. A private site can require both steps. Choose visibility according to your course policy.

## Start in Course Studio

Run `course-kit studio --edit`, choose your course and open **Publish**. Personal mode shows the local preview command. For Guest course or Classroom, enable editing in the sidebar. Enter the planned app URL for Classroom. Select **Preview cloud files**, review the proposed files and approve **Write files**. If the underlying export changes, preview again. Review the Git warnings and settings before continuing to step 2. Run the preview again after committing to refresh the checks.

Studio prepares the local profile only. You control the push, visibility and secrets. The following command-line path performs the same preparation.

## 1. Prepare the course

Use Python 3.12, Git, uv and a kit revision that includes `deploy guide`. From the generated course root with `streamlit_app.py`, a current `uv.lock` and rendered lessons, run

```sh
course-kit deploy guide
```

This creates missing cloud files, refreshes managed runtime requirements and prints deployment settings. It checks each chapter for nonempty MP4, WebVTT and timing files. It reports required files absent from the latest local commit and tracked edits. **A first run can report missing files because it just created them.**

Review `git status`. Commit the cloud entry point and requirements, course code, content and required data. Keep credentials out of Git. The template ignores `assets/video` by default. For small clips approved for repository hosting, use `git add -f -- path/to/clip.mp4` individually. Rerun the guide and push the reviewed branch. Confirm the files appear on GitHub. The command does not push, inspect the remote or publish anything.

## 2. Create the app once

1. Open [Community Cloud](https://share.streamlit.io/), choose **Create app** and select the GitHub repository and pushed branch printed by the guide. If detection fails, select them manually.
2. Set the main file to `cloud/streamlit_app.py` and choose Python 3.12 in **Advanced settings**. Choose an available app subdomain.
3. For guest lessons, skip classroom secrets. For saved work, complete the section below before opening enrollment.
4. Deploy and check the build logs for the runtime dependencies. Review **Share** and test the app link in a signed-out window. Test video, captions, exercises and lab controls.

For updates, rerun the guide, review changes and push to the connected branch. [Community Cloud updates the app](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app/edit-your-app) from GitHub.

## Publish updates to a connected branch

For an existing **single-course** deployment with the course at the Git root, check out the branch connected to Streamlit. Confirm the GitHub repository and branch in the app dashboard. Save any database backup separately. Use only a trusted checkout because exercise checks execute author-supplied Python.

```sh
git fetch origin
course-kit deploy publish
```

The preview reads the existing remote branch. It checks fast-forward ancestry, local media, runtime requirements, content, exercises and Git status. It checks for filenames `.env` and `secrets.toml` in the proposed tree and outgoing history. Review all commits for other credentials, private data and unexpected files yourself. The branch must already exist. Use an ordinary GitHub HTTPS or SSH origin without embedded credentials.

Inspect the printed destination, previous and proposed revisions, outgoing commits and file changes. Confirm this really is the intended Streamlit branch. The CLI cannot read your Streamlit dashboard. Only after review, run the printed command with the full approval digest.

```sh
course-kit deploy publish --approve DIGEST
```

This reruns the checks, pushes the reviewed commit without force, then checks the remote branch revision. A different branch, destination, local revision or previous remote revision requires a new plan. Pushing may start a live deployment immediately. If a connection fails after the push, inspect the remote before retrying.

### Verify and recover

GitHub confirmation alone does not establish that the app started. Check the hosted build logs and open a fresh session. Verify the changed lesson, video seeking, subtitles, exercises and lab. For classrooms check two learner accounts, reviewer access and a restart. Record the verified commit, app URL, verification date, database schema version and private backup reference in the deployment log. Keep credentials and student information out of that log.

On a staging branch rehearse reverting the publication with a **new commit** restoring the last verified tree. For a single ordinary update commit, use `git revert UPDATE_SHA`. For multiple commits, review the complete reversal on a separate branch first. If schema compatibility changed, restore the matching backup to a separate database and reconcile newer submissions before switching. Review and publish the recovery commit with the same checks. Repeat hosted verification. Never assume the previous remote revision was known good.

## Optional classroom setup

For experimental [Supabase email codes](classroom.md#experimental-supabase-email-codes), follow that setup instead of the Google steps below. Keep the existing Google configuration for live courses until account mapping has been rehearsed.

Enable the kit's classroom extra in runtime dependencies, refresh the lock and wire [classroom hooks](classroom.md) into the root app. Substitute your actual app address here.

```sh
course-kit deploy guide --classroom https://my-course.streamlit.app
```

The guide checks for the hook name and dependencies and prints a Google configuration example using your course ID. It cannot verify custom wiring or credentials.

1. In Google Cloud, register the printed redirect URI on a web OAuth client. The callback must match the app address exactly, including `/oauth2callback`.
2. Configure hosted PostgreSQL, back up existing data and [apply the schema migrations](classroom.md) from a trusted environment. Reserve SQLite for local use. For existing student records, rehearse the [data migration](classroom-migration.md) on a copy first.
3. Copy only the TOML starting at `[auth]` through the reviewer subject into Streamlit **Secrets**. Replace all placeholders including the random cookie secret and the instructor's verified subject. Preserve unrelated settings.
4. Test with separate learner and reviewer accounts. Verify submissions survive restart and each learner sees only their own work.

## Troubleshooting

- **“You do not have access to this app or it does not exist”** before the course loads means you should first check the app URL in the owner's dashboard and [viewer access](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app). For private apps, invite intended viewers and test with an invited account. Changing classroom credentials cannot resolve this screen.
- **Video works locally only**. Check the exact filename and capitalization in the deployed GitHub branch. A local Git check cannot prove the host received a playable file.
- **Build installs rendering packages**. Use an accessible kit release or Git revision. Move rendering and narration packages to dependency groups. Local editable paths cannot travel with the app.

## Individual commands for automation

`course-kit deploy init --target streamlit-cloud` creates missing cloud/streamlit_app.py and cloud/secrets.toml.example. `course-kit deploy prepare` also exports cloud/requirements.txt from the lock without default groups or the project itself. The entry point imports local code from src. Local authoring groups remain available. Existing entry points are preserved. Back up custom requirements and reconcile their packages in pyproject.toml before moving them aside.

`course-kit deploy check` compares the export and checks local chapter files without writing the profile. Use it in CI after preparing and committing the profile.

## Verify a guest revision and rehearse recovery

On an isolated staging copy with Git metadata, set COURSE_SHOW_REVISION=1 in its environment. This exposes the checkout revision in the sidebar. Leave it unset for normal use. In a clean checkout of the expected course commit with Playwright and its Chromium installed, run the following with the exact first-part chapter label.

```sh
course-kit recovery smoke https://example.streamlit.app "1. A Kalman filter in one update" ../guest-check.json
```

This guest probe expects the standard player, a visible matching Git revision, playback, loaded captions and a successful midpoint seek. A login screen, locked chapter, iframe player or missing Git checkout cannot pass this probe. Check interactive players separately. Save the report alongside the branch, previous commit, classroom checks and compatible backup ID. Mark a revision known good only after those checks pass.

For local SQLite choose a private location outside Git. The first command prints a SHA256. Use that saved value as DIGEST on the second command. Never use a live database as the restore destination.

```sh
course-kit recovery snapshot classroom.db ../backup.db
course-kit recovery snapshot ../backup.db ../rehearsal.db --expected DIGEST
```

Verify progress, submissions and feedback against the rehearsal database. For hosted PostgreSQL use the provider's isolated restore instead. Freeze writes before a cutover, reconcile attempts received since backup and verify a compatible release against the copy. Revert code through a reviewed Git revert, regenerate the publication plan, verify staging again and only then switch traffic. Preserve both originals until reconciliation is complete.
