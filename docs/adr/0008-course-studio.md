# ADR 0008: Course Studio, a separate local authoring app on the services

Status: accepted for Phase 6 (awaiting review) · 2026-12-07

## Context

Authors need to see a course as a whole (curriculum, lessons, narration, media and their freshness,
validation), change it safely and run builds and AI requests without typing commands. The services
for all of this exist (Phases 2 to 5). The learner app must stay exactly as it is, the Studio must
never be required by a course, and expensive or risky work must never run because a page reran.

## Decision

1. **A separate Streamlit app in `course_kit.studio`, started by `course-kit studio [--course DIR ...]
   [--port 8601] [--edit] [--no-browser]`.**
   - It runs as its own process with an explicit list of course roots (`COURSE_KIT_STUDIO_COURSES`);
     `COURSE_ROOT` is removed.
   - It listens on `localhost` only, by default on port 8601, so it runs next to course apps on 8501.
   - The launcher (`studio/launch.py`) is standard library only, so `course-kit --help` and every other
     command never import Streamlit. Streamlit is a base dependency of course-kit, so no new extra is
     needed. The MVP technology can change because Studio only calls the services.
2. **Layout:**
   - left, the course explorer: course picker, an "open folder" check through `course_root`, a lesson
     tree with the worst artifact status and the validation problem count per lesson, and part load
     errors;
   - center, the lesson workspace: Content, Narration (cue audio players, script), Video (player with
     captions, statuses with evidence, teacher slides), Activity (activity text and the learner-app
     preview), Instructor (part and course fields), Source (the scene class read with `ast`, render
     inputs, source previews) and Validation;
   - right: Assistant, Build and Jobs.
3. **Read-only by default, two locks for writing.**
   - Write controls appear only when Studio was started with `--edit` and the author enabled editing
     for the course in the sidebar. Opening and browsing write nothing: tested on fixtures, and on
     the three real courses with file snapshots.
   - Reads go through the authoring services with explicit roots, cached in `st.cache_data` under a
     cheap fingerprint (paths, sizes, modification times) so edits are seen on the next rerun.
   - Studio never imports course code: scenes are read with `ast`, and the course's app runs in its
     own process.
4. **Every change is previewed and approved by digest.**
   - Field and cue edits use `preview_field_edit` and `preview_cue_text`, then `apply_proposal`.
   - AI requests use `plan_operation` and `submit_job`. Revisions and explanations then show a
     reviewed change set (`apply_job_changes` or `discard_job_changes`); a cue rewrite becomes a cue
     proposal.
   - Builds use `plan_build`, `plan_tools` and `submit_job`.
   - The approval card lists the approvals in plain words (for example "sends course content and
     source material to the GitHub Copilot service").
   - Buttons only submit jobs. A fragment polls the active job every 2 s and reruns the app when it
     finishes; Cancel and Resume use the job API.
5. **The learner app on request.** "Start the learner app" runs the course's own command
   (`uv run --frozen streamlit run streamlit_app.py`, on `localhost` and a free port, detached) and
   shows it in an iframe; `build/studio/services/learner.json` records it. It is never started on open
   or on a rerun, and "Stop" kills its process tree.
6. **Robust to broken content.** A part that cannot load is shown as an error. Its chapters are left
   out of the explorer and the build plan (where it is listed as blocked), and every other lesson stays
   usable.

## Consequences

- Courses, their apps and every command work without Studio. Studio adds no dependency and changes
  no course file until an author approves a change.
- App-shell texts reused in Studio (the slide player) fall back to English, because Studio has no
  implicit course. Studio's own texts are English only; it is an authoring tool, not part of the
  learner shell's `i18n` contract.
- Studio inherits the limits of ADR 0005 and 0006: approved commands, scenes and agents run with the
  user's rights.
