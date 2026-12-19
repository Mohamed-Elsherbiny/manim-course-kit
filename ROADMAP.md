# Course Kit development roadmap

[Resume work](docs/progress.md) · [Reference course](https://github.com/Mohamed-Elsherbiny/rls-to-kalman-course) · [Current capabilities](README.md)

[Stable core 1.0.0](https://github.com/Mohamed-Elsherbiny/manim-course-kit/releases/tag/v1.0.0) covers local production, playback, classroom tools and exports. The owner deferred hosted and live provider verification to 1.1 on 2026-12-17. [Release evidence](docs/progress.md)

Baseline 0.3.0 at 456a9d1. Versions below are proposed milestones. A checked item means implemented and tested on the working branch. Record published tags separately. Keep the offline, anonymous course usable with no cloud credentials. Use the reference course in a disposable checkout, with synthetic submissions and an isolated database. Keep estimation algorithms, recordings, instructor identities and course-specific prompts in that repository.

## PDF to classroom · working order from 19 December 2026

Keep earlier task IDs and evidence. A local pass alone cannot close a hosted task.

- [x] P0.1 Prepare a standard Quick lesson for classroom publishing. Preview managed files, lock the classroom runtime, preserve media and add a written response. Check repeated setup and lock failure.
- [x] P0.2 Rehearse locally with two fictional learners and a teacher. Persist responses and feedback in SQLite outside the project. Export a gradebook.
- [x] P0.3a Add Publish my course, guided provider setup, a reversible storage check, a reviewed first upload to an empty GitHub repository and a manual verification checklist. Rehearsed the public [guest app](https://course-kit-robot-demo.streamlit.app) separately from the isolated Supabase database.
- [x] P0.3b Implement optional private sign-in alongside guest practice for the [robot demo](examples/classroom/README.md). Add verified teacher mapping, enrollment, learner submissions, completion and feedback. Tested the UI with simulated Auth and REST responses and the PostgreSQL policies with synthetic identities in a rolled-back transaction.
- [ ] P0.3c Next verify hosted sign-in with one confirmed teacher and two learners, denied access before enrollment, logout, saved feedback after restart and recovery on an isolated copy. The test project has no Auth accounts yet. Keep the public lesson available.
- [ ] P0.3 Finish hosted onboarding (04.7, 06.5, 09.1, 10.4). Studio can preview and apply database changes from private settings. Add guided repository creation, callback and reviewer setup, separate approval for publication, deployed revision and media checks. Prove a submission survives restart, another learner cannot see it, and restoration works on an isolated copy.
- [ ] UX.3 and 13.2 in parallel. Verify clean Windows and Mac installation, repair and offline restart. Autosave drafts and resume interrupted work. Pilot with five instructors, aiming for four independent first lessons in 30 minutes and four successful classroom setups.
- [ ] P1 (08.3, 08.4, 12.1, 15.2, 16.1). Review multi-lesson outlines before rendering, preserve attempts across revisions, rebuild affected scenes, publish large media separately and verify a second course with matching chapter IDs.
- [ ] Record each classroom task in MkDocs with synthetic accounts. Review pilot results before committing to a frontend replacement or additional design providers.

## Teacher experience · next implementation priorities

Aim for a first narrated interactive lesson from a lecture PDF in 30 minutes without writing code.
Measure setup, editing and rendering separately with 3–5 instructors on clean machines. Record where
they need help, whether they can correct a mistake and whether a student can open the result.
This is a target to test. Keep hosted verification in 1.1 independent of local work.

- [x] UX.1 Give a new teacher an editable example and an offline self-study exercise to download without an account.
- [ ] UX.2 Guide teachers through material import, course planning, generation and review. Test the first chapter with real files and a signed-in provider. Let teachers edit the generated outline before rendering. Keep the full Studio available.
- [ ] UX.3 Prioritize installation from 13.1. Test a desktop launcher on Windows and macOS with missing dependencies, progress, repair and a clean uninstall that preserves courses.
- [x] UX.4 Simplify natural-language revisions. Show what changes, preview affected cues, approve or undo, and verify recovery after interruption.
- [ ] UX.5 Complete provider choice and offline authoring (12.1–13.2), then simplify sharing (15.1–15.2). Describe hosting requirements and costs before publishing.
- [ ] UX.6 Offer reusable teaching templates with sample lessons and illustrations (14.1–14.2). Use pilot results to decide whether to invest in the timeline and web frontend (1.6–2.0).

### Guided course preview · [Usage and evidence](docs/guided.md)

- [x] Import a PDF passage into editable scenes, review a local model proposal, and save a validated
  lesson with a fixed Manim template. No generated Python runs on this path.
- [x] Download and restore scripts, adjust holds, reorder scenes, undo structural edits and
  reuse rights-labelled PNG and SVG artwork.
- [x] Export static practice pages with bundled media or text alone. Test seeking and captions under
  a project subpath. A separate local HTTPS origin passed the external checks. Public hosting is unverified.
- [ ] Verify the signed-in path, native setup, provider-specific tasks, disconnected voice setup and
  instructor pilot below. A user study is still needed before the frontend decision.

## Working through a milestone

Start at the first open ID in the [checkpoint](docs/progress.md). Read the relevant code and tests on the current branch. Verify the baseline, implement one vertical slice, test both default and enabled paths, and update the checkpoint in the same commit. Record failed checks and the precise next action even if a slice is unfinished. Use one reviewable PR per coherent change. After each merge, resume from the merged branch. If interrupted before merge, resume on the PR branch. A weekly usage reset requires no reconstruction of chat history.

At each release, verify a newly generated course and an upgraded course. Run Ruff, pytest, content validation, exercise checks, a draft render, caption playback and a browser smoke test. Use the six reference chapters across both teaching strategies. Record tools, versions, skipped checks and migration instructions. Update changelog, version and release notes together. After publication record the actual tag, date, migration results and next ID. Keep old checkpoint entries. Release and production rollout are distinct from implementation.

## 0.4 · Classroom infrastructure and Canva pilot

- [x] 04.1 Public UI hooks. Support account navigation, additional pages, chapter reflections and exercise actions. Preserve run(render_lab), prevent cross-session leakage, respect locked chapters and test callback order. Replace runtime patching in a disposable reference-course adapter.
- [x] 04.2 Deployment profile. Separate runtime, render, dev and narration dependencies. Generate a Community Cloud entry point, runtime requirements from the lock file and example secrets. Audit factory sync commands before changing defaults. Add deploy init/check/prepare with idempotent output, missing media checks and actionable errors. Smoke-test a clean Python 3.12 runtime without Cairo or Torch.
- [x] 04.3 Identity and storage. Define anonymous, learner and instructor roles. Add optional Streamlit OIDC with Google configuration, SQLite for local use and PostgreSQL/Supabase for hosted use. Version migrations, test rollback on a copy, scope queries by course and account, and enforce review privileges in the service. Test two learners, a reviewer and an unconfigured app.
- [x] 04.4 Submissions. Port the reference course's editor snapshot, confirmation, reflection criteria, question versions, attempts and My submissions. Preserve unsaved edits after Check. Test duplicate clicks, interrupted saves, reloads and simultaneous submissions. Keep learner code in the browser.
- [x] 04.5 Instructor review. Provide student and question views, pending filters, feedback history, rubrics, deadlines, cohorts and gradebook CSV. Add optional persisted progress with local fallback. Test feedback isolation, revisions, safe CSV output and restart recovery.
- [x] 04.6 Experimental Canva import. Use a course-local PNG manifest with design/page IDs, dimensions, hashes, source and reuse rights. Register each used file via record_input. Reproduce the vehicle pilot, replace one asset and verify only affected chapters render. Keep manual exports usable offline.

## 0.5 · Hybrid production

- [x] 05.1 Define validated visual style and per-cue storyboard schemas. Specify palette roles, typography, caption bounds, layout, anchor points, motion, narration, data source, native/hybrid mode and fallbacks. Reject missing cue IDs and incompatible dimensions.
- [x] 05.3 Compose independent PNG layers and compatible local SVGs in Manim. Support timed clips with regenerated timing, WebVTT and teacher slides. Preview and approve designs in Studio. Keep equations, trajectories and data transforms in code.
- [x] 05.4 Extract tested scientific primitives for densities, covariance ellipses, uncertainty bands, plots, paths, matrices, block diagrams and sensor geometry. Verify axis scaling, units and degenerate cases. Use shared experiment fingerprints in videos and labs.
- [x] 05.5 Benchmark all six lessons. Pair arm art with LS residuals, sensor acquisition with RLS updates, gyro with state prediction, IMU with fusion, radar with range/Jacobian and robot art with landmark dropouts. Compare render time, asset reuse, legibility and numerical agreement.

- [x] 05.6 Add a Publish wizard to Course Studio. Support personal preview, guest lessons and classroom setup. Preview file changes, require explicit approval, check Git media and show the callback and hosting settings. Test read-only mode and course switching.

## 0.6 · Quality and Course Studio

- [x] 06.1 Sample start, motion and end frames per cue. Check clipping, unintended overlap, font size, contrast, caption clearance, resolution, pace, speech alignment and data fingerprints. Provide timestamped evidence and intentional exceptions.
- [x] 06.3 Add storyboard, design, voice, assessment, quality and deployment workspaces to the existing planner. Preview individual cues, change voice/speed/pronunciation, show downstream rebuild costs and support cancel/resume. Test a one-cue edit through final packaging.
- [x] 06.4 Exercise agent presets for local and OpenAI-compatible backends through the existing agent loop. Report time, usage and failures on the same small course fixture.

- [x] 06.5 Validate classroom settings without displaying credentials. Preview pending database versions, initialize explicitly and test repeated runs, failed migrations and rollback.

## 0.7 · Learning and feedback

- [x] 07.1 Pause video at designated cue boundaries for predictions and hints. Preserve seek, replay, caption access and resume behavior. Verify keyboard navigation and teacher mode.
- [x] 07.2 Ground tutoring in authorized transcripts, notes and activity parameters. Cite chapter and timestamp, handle missing evidence and avoid disclosing restricted solutions. Require instructor review for generated grading suggestions.
- [x] 07.3 Add scientific rubric callbacks for RMSE, stability, covariance and innovation checks using trusted reference computations. Test known correct, incorrect and borderline submissions. Keep a human override trail.
- [x] 07.4 Aggregate completion, attempts, misconceptions and review queues by cohort. Document retention, export and deletion. Check counts against synthetic events and enforce course-level access.

- [x] 07.5 Add optional Supabase email codes alongside OIDC. Verify email delivery, expiry, logout, account mapping and reviewer isolation on staging. Preserve existing identities and the anonymous path.

## 0.8 · Publishing and languages

- [x] 08.1 Generate PDF notes, PPTX slides, revision summaries, exercise sheets, solution keys and notebooks from shared content. Extend existing notebook and teacher-slide support. Test equations, figures, page breaks and learner/instructor separation.
- [x] 08.2 Build parallel English and French editions with stable cue IDs, terminology, independent audio/timings, translated visual labels and shared numerical data. Flag stale translations and verify both editions after a source edit.
- [x] 08.3 Add local, GitHub Releases, Supabase, S3-compatible and external media adapters with checksums, captions and range playback checks. Validate an LMS export against a selected target platform and document supported interactions.

- [x] 08.4 Host a catalog of courses under one login and database. Scope navigation, media, sessions, enrollment, submissions, feedback and reviewer grants by course. Test switching between two courses with identical chapter IDs.

## 0.9 · Deployment automation

Local planning and recovery are implemented. See 09.1 below for hosted verification.


## 1.0 · Stable release

- [x] 10.1 Freeze the public API, extension contracts, schemas and CLI after compatibility tests. Provide versioned migrations, dry runs, backups, rollback and deprecation guidance from 0.3 onward.
- [x] 10.2 Automate clean installs, template upgrades, browser tests, reference renders, accessibility checks, database recovery and hosted smoke tests. Establish measured performance and cost budgets.
- [x] 10.3 Publish instructor, contributor and migration guides plus a reproducible example. Verify the release candidate from a built wheel, document known limitations and record the stable tag and maintenance backlog.

## 1.1 · Experimental hosted and provider checks

Retain the original IDs for continuity. Verify each integration before promoting it to stable support.

- [ ] 04.7 Reference migration. Compare all six chapters, submission snapshots, feedback, CSV and Cloud startup against the deployed course's documented checks. Ship a migration guide and a rollback path before upgrading the live app.
- [ ] 05.2 Add a provider interface for local art, Canva and optional generated illustrations. Use MCP for design creation and review where available. Use authenticated REST jobs for supported template autofill and export. Verify account capabilities, poll with bounds, retry transient failures, download atomically, cache by revision and verify hashes. Keep credentials and temporary URLs out of Git. Test provider failure and offline replay.
- [ ] 06.2 Add optional multimodal teaching review after deterministic checks. Bound repair rounds and spend, show before/after frames, preserve approvals and report unresolved issues. Verify with seeded layout and numerical defects.
- [ ] 09.1 Generate a reviewed publication plan for the connected branch. Run checks before push, verify the hosted revision and media, and record a known-good revision. Rehearse rollback with compatible database backups. Require explicit approval for external changes.
- [ ] 10.4 Verify Create → Preview → Publish from a clean installation for personal, guest and classroom use. Repeat with a second course sharing the deployment and document provider steps that still need an owner.

## 1.2 · AI provider choice and local generation

- [ ] 12.1 Let teachers choose a provider and model for planning, code generation and visual review in Studio and the CLI. Keep existing Copilot and command configurations working. Support Ollama first, then an OpenAI-compatible endpoint. Check model capabilities before each task and never switch to a cloud service without approval.
- [ ] 12.2 Give local models a controlled way to read approved sources, propose course edits and repair failed renders. Restrict writes to the course workspace, isolate generated code, cap retries and show the teacher the changes before final rendering.
- [x] 12.3 Build a small lesson with a real, openly licensed local model and no Copilot login. Test a failed render and recovery. Record model licence, hardware, runtime, output quality and unresolved errors. Report vision results separately from the simulated review checks in 06.4.

## 1.3 · Subscription-free setup and authoring

- [x] 13.1 Add a setup wizard with manual, local AI and hosted AI options. Check dependencies, available memory and model downloads. Explain which steps need internet access and which may incur charges.
- [ ] 13.2 After initial setup, disconnect the network and create, revise, narrate, render and play a lesson with Manim, Kokoro and Streamlit. Repeat with AI disabled. Verify that neither path needs Copilot, Canva or cloud credentials.

## 1.4 · Reusable illustrations

- [ ] 14.1 Build a searchable library on the existing artwork manifest and provider work in 05.2. Support local PNG and SVG files, manual Canva exports and optional connected providers. Preserve attribution, reuse rights and revision hashes across courses.
- [x] 14.2 Reuse one illustration in two courses, update it in one and verify that only dependent scenes rebuild. Confirm both courses still render offline without a Canva account.

## 1.5 · Static HTML publishing and video delivery

- [x] 15.1 Export a learner-only site with navigation, videos, captions and browser-compatible exercises. Keep Streamlit for Python simulations. List unsupported activities before export and provide a snapshot or link for each. Exclude answer keys, credentials and classroom records.
- [ ] 15.2 Reuse the media adapters from 08.3. Test bundled and externally hosted video, seeking, captions and missing media on a static server under a project subpath. Document deployment to GitHub Pages or Netlify without committing large videos to Git.

## 1.6 · Visual editing in Course Studio

- [ ] 16.1 Add a storyboard and timeline for moving scenes, adjusting cue timing and previewing synchronized narration, captions and artwork. Support undo and preserve hand-written Manim code. Verify that a single cue edit rebuilds only affected outputs.

## 2.0 · Evaluate a dedicated web Studio

The [local prototype and browser measurements](experiments/studio/README.md) cover scene editing,
export and an automated accessibility check. Keep Streamlit until instructor testing is complete.

- [ ] 20.1 Compare the Streamlit editor with a React and FastAPI prototype using the same editing and publishing tasks. Measure teacher task completion, timeline responsiveness, accessibility and maintenance cost. Proceed with migration only if the results justify it. Keep the Python core, CLI, existing course files and Streamlit player usable independently.
