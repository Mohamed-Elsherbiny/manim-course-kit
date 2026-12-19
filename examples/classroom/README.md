# Robot classroom rehearsal

[Open Streamlit Community Cloud](https://share.streamlit.io/) and select **Create app → Paste GitHub URL**. Use this file link.

    https://github.com/Mohamed-Elsherbiny/manim-course-kit/blob/main/examples/classroom/streamlit_app.py

Choose Python 3.12 in Advanced settings. Review visibility before deploying. This example contains only public demonstration content. With no classroom settings it opens in practice mode. Check playback, seeking and captions.

## Try the hosted classroom

[Open the robot lesson](https://course-kit-robot-demo.streamlit.app). Guest practice remains available. The **Private classroom sign-in** toggle in the sidebar uses the demonstration project's publishable client key. Never enter production credentials. The Teacher display switch grants no review permissions.

1. The project owner creates dedicated test accounts in Supabase Authentication → Users. Verify ownership of each email before confirming it. The verified address reserved in the private staging database gets the teacher role.
2. Sign in with a test learner account. Give the displayed user ID to the teacher privately. The teacher enters that ID under **Instructor review → Enroll learner**. Refresh the learner view.
3. Use **Submit written answer** and **Save chapter completion** in the sidebar. Ordinary practice fields remain unsaved. Sign out after testing.
4. Sign in as teacher to return feedback. Check the first learner sees it and a second learner cannot. Use fictional answers only.

This optional path is specific to the hosted example. Forks should replace the demo endpoint and publishable key with their own configured provider or use the separate classroom settings below. Access is restricted by database policies. The code and video are public.

## Alternative deployment with private classroom settings

Use a separate test database and fictional responses. Never commit secrets, passwords or account identifiers. The Supabase management connection used to prepare a project does not authenticate the running app.

1. Prepare the [classroom schema and sign-in](../../docs/classroom.md) for course ID `robot_staging`. If already initialized, check the three schema versions. Keep database access on the server. Use the Supabase session pooler for IPv4.
2. In **Streamlit → App settings → Secrets**, configure sign-in and the database URL. For the optional email-code path, set the email template to show the code and provision the test users in advance. Use the same issuer for the reviewer and both students. For Google, use the Google issuer and verified subject IDs instead.
3. Add the following enrollment settings to the private configuration. Replace placeholders, adding a separate student block for each test account. Keep the reviewer separate.

```toml
[[classroom.reviewers.robot_staging]]
issuer = "https://PROJECT_REF.supabase.co/auth/v1"
subject = "REVIEWER_USER_ID"

[classroom.courses.robot_staging]
save_progress = true

[[classroom.courses.robot_staging.students]]
issuer = "https://PROJECT_REF.supabase.co/auth/v1"
subject = "LEARNER_A_USER_ID"
cohort = "pilot"

[[classroom.courses.robot_staging.students]]
issuer = "https://PROJECT_REF.supabase.co/auth/v1"
subject = "LEARNER_B_USER_ID"
cohort = "pilot"
```

With classroom settings present, only enrolled learners and reviewers can open the course in the app. The example source and video remain public on GitHub.

4. As A, open the chapter, preview and confirm a written reflection. Verify B cannot see it. Sign in as reviewer, save feedback and download the gradebook. Restart the app and confirm A sees the feedback. Test an unlisted account too.
