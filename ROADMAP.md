# Course Kit development roadmap

[Resume work](docs/progress.md) · [Reference course](https://github.com/Mohamed-Elsherbiny/rls-to-kalman-course) · [Current capabilities](README.md)

[Stable core 1.0.0](https://github.com/Mohamed-Elsherbiny/manim-course-kit/releases/tag/v1.0.0) covers local production, playback, classroom tools and exports. The owner deferred hosted and live provider verification to 1.1 on 2026-12-17. [Release evidence](docs/progress.md)

Baseline 0.3.0 at 456a9d1. Versions below are proposed milestones. A checked item means implemented and tested on the working branch. Record published tags separately. Keep the offline, anonymous course usable with no cloud credentials. Use the reference course in a disposable checkout, with synthetic submissions and an isolated database. Keep estimation algorithms, recordings, instructor identities and course-specific prompts in that repository.

### Evidence from 19 December

- [x] P0.3c guest subset. Open the hosted chapter and confirm playback, keyboard seeking and a loaded caption track. Staging has no confirmed accounts. The deployed revision, private roles, recovery and isolation remain open.

- [x] UX.2 preparation. [Instructor protocol and offline scoring](docs/pilot.md) separate lesson and classroom targets. No instructor results yet.

- [x] ED.2–3 preparation. [Two editable lessons, metadata and notebook](examples/learning_cards/README.md) with synthetic data. Independent review, adaptation and classroom trials remain open.

- [x] 14.1 offline bridge. [Import a cached Canva revision](docs/canva.md#reuse-a-cached-design-in-studio) into the searchable library with attribution and rights. Live provider tests remain under 05.2.

### Independent development alongside the instructor pilot

[Try the controls and reports](docs/independent-tools.md). Keep the instructor test baseline on PR #5 unchanged.

- [x] 12.1a Guided chat policy and a fixed plain-text model check in Studio and the CLI. Code generation, vision and live provider checks remain separate.

- [x] 16.1a Select a rendered chapter and cue for playback with measured captions. Keep draft time estimates separate. Full synchronized editing remains open.

- [x] ED.3a Generate editable using and explaining prompts with prerequisite IDs. Link earlier chapters and offer learner-selected practice in static HTML. Human review remains open.

- [x] ED.4a Exercise a group discussion rule on synthetic ratings, including missing and sparse evidence. No automatic collection. Teacher dashboard integration and ED.7 evaluation remain open.

- [x] 09.1a Inventory media sizes, missing files and conflicting destination names locally. A 6 GiB sparse-file rehearsal tested planning only. Real transfer, recovery and hosted verification remain open.

## Education and research track

[Pedagogical foundations, example lesson and study protocols](docs/PEDAGOGICAL_FOUNDATIONS.md)

Keep P0.3c first. Prepare the lesson and review criteria alongside UX.2. The items below are proposals, independent of release numbering. Record evidence in the checkpoint before checking an item. Preserve anonymous offline use, existing course files and the `manim-course-kit` package name.

- [ ] **ED.1 · Classroom access.** Reuse P0.3c, UX.2 and the independent publishing trial. Report all three separately. For 1.5, verify externally hosted video, caption sync, keyboard playback and offline fallback on a second device. Record the deployed revision and rollback result.

- [ ] **ED.2 · Reviewed lesson.** Pilot one system identification learning card and the scalar gain example in the reference course. Connect prediction, narrative, linked experiments, explanation and independent Python verification. Check a deliberately incorrect model and a stale animation. Require separate scientific and teaching reviews, including AI corrections.

- [ ] **ED.3 · Reusable exercises.** Trial optional objective, difficulty, prerequisite, using/explaining, misconception, provenance and review metadata outside the engine. Have another instructor adapt a lesson and run the notebook. Recheck old courses unchanged before proposing schema changes.

- [ ] **ED.4 · Two feedback loops.** Build on 07.1–07.4. Use synthetic responses to verify that a misconception leads to relevant practice and a teacher discussion prompt. Reconcile counts, show missing evidence and test sparse data, privacy, deletion and cross-course isolation before research use.

- [ ] **ED.5 · Authoring evidence.** After UX.2, compare conventional and assisted creation and revision of equivalent six-chapter materials. Report active effort, rendering, cost, corrections and quality. Package the reproducible example and related-work comparison for the framework paper.

- [ ] **ED.6 · Learning evidence.** After ED.2 and study approval, compare conventional, multimedia and guided lessons with matched objectives. Score unseen explanations, coding and delayed transfer separately from satisfaction. Report uncertainty and limitations before claiming educational gains.

- [ ] **ED.7 · Optional adaptive guidance.** After ED.4 and usable assessment evidence, compare knowledge estimates with a simple prerequisite rule on held-out learners. Check calibration, abstention and override. Require prospective transfer evidence before wider rollout or an adaptive-learning claim.

- [ ] **ED.8 · Community reuse.** After ED.3, test an independently rebuilt resource bundle with explicit reuse rights. Review IFAC TC 9.4, Resourcium and Exerplaza compatibility. Pilot a simulation-to-measured-data exercise before considering hardware adapters. Record maintenance effort before expanding hosting.

## PDF to classroom · working order from 19 December 2026

Keep earlier task IDs and evidence. A local pass alone cannot close a hosted task.

- [x] P0.1 Prepare a standard Quick lesson for classroom publishing. Preview managed files, lock the classroom runtime, preserve media and add a written response. Check repeated setup and lock failure.
- [x] P0.2 Rehearse locally with two fictional learners and a teacher. Persist responses and feedback in SQLite outside the project. Export a gradebook.
- [x] P0.3a Add Publish my course, guided provider setup, a reversible storage check, a reviewed first upload to an empty GitHub repository and a manual verification checklist. Rehearsed the public [guest app](https://course-kit-robot-demo.streamlit.app) separately from the isolated Supabase database.
- [x] P0.3b Implement optional private sign-in alongside guest practice for the [robot demo](examples/classroom/README.md). Add verified teacher mapping, enrollment, learner submissions, completion and feedback. Tested the UI with simulated Auth and REST responses and the PostgreSQL policies with synthetic identities in a rolled-back transaction.
### Next decision · can an instructor run a small class independently?

The local workflow is ready for instructor testing. The hosted classroom is ready for a controlled
rehearsal. Keep guest practice available and use synthetic submissions until the private checks pass.
The order below takes precedence over version numbering. Record the revision, environment, result
and first failure for each trial in the [checkpoint](docs/progress.md). Omit identities and secrets.

#### 1. Verify the hosted robot lesson first

- [ ] P0.3c Follow the [hosted rehearsal](examples/classroom/README.md#try-the-hosted-classroom)
  with one confirmed teacher and two confirmed learners on staging. Confirm the deployed revision
  and check playback, seeking and captions as a guest. Provision any missing test accounts privately.
  Verify the teacher role and deny private submissions before enrollment.
  **Partial hosted result (19 December 2026):** public lesson startup, playback, keyboard seeking
  and loaded captions verified. Teacher display did not grant review access. Exact deployed commit
  and private flows remain unverified; staging had zero Auth accounts. Teacher animated slides reported
  a media-load error. See the [checkpoint](docs/progress.md#resume-here) for the next actions.
- [ ] Enroll both learners. Have A submit an answer and save completion. Return teacher feedback.
  Verify B cannot read A’s record or feedback. Sign out on the same browser and check that guest
  practice still works without exposing saved work.
- [ ] Restart the app and confirm A can retrieve the answer, completion and feedback. Restore a backup
  to an isolated copy and compare those records. Record any failure before expanding the pilot.

#### 2. Make the first lesson repeatable in parallel

- [ ] UX.3 / 13.2 Test installation, repair and relaunch on clean Windows and macOS machines.
  After initial downloads, disconnect the network. Create, revise, narrate, render and play a lesson
  with local AI and again with AI off. Investigate the [voice telemetry observation](docs/progress.md)
  and record any network attempts. Interrupt editing and rendering to test autosave and recovery.
- [ ] UX.2 Give five instructors a lecture PDF. On a prepared machine, time each person from import
  to an edited, narrated lesson with an exercise that a learner can open. Target **4 of 5 within
  30 minutes without help**. Log setup time separately, then editing time, render time and every
  point where assistance was needed. Fix the most frequent blocker and repeat the failed task.

#### 3. Test publishing beyond the prepared demo

- [ ] P0.3 / 09.1 Guide repository creation, callback and reviewer setup. Reuse the database preview
  (06.5). Show uploads, visibility and costs before explicit publication approval. Verify the deployed
  revision and media, then rehearse rollback to the known-good version with compatible data.
- [ ] After P0.3c passes, ask the same five instructors to publish a test class, enroll a learner and
  return feedback visible after sign-in. Target **4 of 5 independent setups**. Document the steps
  in MkDocs with synthetic accounts. Report this result separately from the 30-minute lesson test.
- [ ] Before wider rollout, repeat with two courses sharing chapter IDs (08.4, 10.4). Check access,
  submissions and feedback after switching courses. Complete the six-chapter migration rehearsal
  (04.7) before upgrading the reference deployment.

#### 4. Expand after the pilot

- [ ] P1 Start with a two-lesson outline approved before rendering. Edit one cue, rebuild only
  affected outputs and preserve learner attempts. Use a representative large course to verify
  external video delivery, captions, seeking and missing-file handling without committing video
  to Git (08.3, 15.2). Move delivery earlier if upload size blocks the pilot.
- [ ] Use observed instructor difficulties to prioritize provider choice (12.1), artwork search
  (14.1) and timeline editing (16.1). Keep live Canva and vision checks independent. Revisit
  the frontend decision (20.1) only after comparing the same tasks with instructors.

## Teacher experience · implementation checklist

- [x] UX.1 Give a new teacher an editable example and an offline self-study exercise to download without an account.
- [ ] UX.2 Guide teachers through material import, course planning, generation and review. Test the first chapter with real files and a signed-in provider. Let teachers edit the generated outline before rendering. Keep the full Studio available.
- [ ] UX.3 Verify the setup wizard from 13.1 on clean machines. Test a desktop launcher on Windows and macOS with missing dependencies, progress, repair and a clean uninstall that preserves courses.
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

- [x] 14.1 Build a searchable library on the existing artwork manifest and provider work in 05.2. Support local PNG and SVG files, manual Canva exports and optional connected providers. Preserve attribution, reuse rights and revision hashes across courses.
- [x] 14.2 Reuse one illustration in two courses, update it in one and verify that only dependent scenes rebuild. Confirm both courses still render offline without a Canva account.

## 1.5 · Static HTML publishing and video delivery

- [x] 15.1 Export a learner-only site with navigation, videos, captions and browser-compatible exercises. Keep Streamlit for Python simulations. List unsupported activities before export and provide a snapshot or link for each. Exclude answer keys, credentials and classroom records.
- [x] 15.2 Reuse the media adapters from 08.3. Test bundled and externally hosted video, seeking, captions and missing media on a static server under a project subpath. Document deployment to GitHub Pages or Netlify without committing large videos to Git.

## 1.6 · Visual editing in Course Studio

- [ ] 16.1 Add a storyboard and timeline for moving scenes, adjusting cue timing and previewing synchronized narration, captions and artwork. Support undo and preserve hand-written Manim code. Verify that a single cue edit rebuilds only affected outputs.

## 2.0 · Evaluate a dedicated web Studio

The [local prototype and browser measurements](experiments/studio/README.md) cover scene editing,
export and an automated accessibility check. Keep Streamlit until instructor testing is complete.

- [ ] 20.1 Compare the Streamlit editor with a React and FastAPI prototype using the same editing and publishing tasks. Measure teacher task completion, timeline responsiveness, accessibility and maintenance cost. Proceed with migration only if the results justify it. Keep the Python core, CLI, existing course files and Streamlit player usable independently.

## Ticket queue and evidence

Use the first unblocked P0 ticket, then P1 integration, P2 development and P3 studies. These are scheduling priorities. The original P1 outline is a feature name. Keep the working order above. Each time work starts, stalls, passes checks or merges, update this table and the [checkpoint](docs/progress.md) with the issue, revision or PR, evidence and next action. Link new work to an issue before implementation. Put each ID as a separate token in the scope column. Run `python -m unittest discover -s tests -p test_roadmap_tickets.py` to check coverage. Leave parent tasks open until their own acceptance checks pass.

This index includes pending work from PRs #4–#6. CI success alone does not mean a change has merged or reached a live classroom.

| Ticket | Priority | Roadmap scope | Evidence and next step |
| --- | --- | --- | --- |
| [#11](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/11) | P0 | P0.3b P0.3c ED.1 | Pending authorized classroom testing. See #11 for the acceptance checklist. |
| [#25](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/25) | P0 | P0.3 09.1 | [PR #33](https://github.com/Mohamed-Elsherbiny/manim-course-kit/pull/33) in review. Four local checks passed. Follow-up in #17. |
| [#8](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/8) | P0 | 13.2 | PR #23 passed CI. Synthetic narration diagnostics only. |
| [#12](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/12) | P0 | UX.3 13.1 13.2 | Needs clean Windows and macOS hosts. Verify interrupted setup, offline voice and repair after #8. |
| [#18](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/18) | P0 | UX.2 ED.5 20.1 | Needs five instructors. Separate creation from publishing. Use observed friction to prioritize provider, art, timeline and frontend work. |
| [#17](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/17) | P0 | P0.3 09.1 10.4 08.4 | After #11 and #25, rehearse shared publishing, enrollment and rollback. Verify two courses with overlapping IDs. |
| [#7](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/7) | P1 | 04.7 | PR #22 passed CI for frozen SQLite comparisons. |
| [#10](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/10) | P1 | 04.7 09.1 | Needs private six-chapter rehearsal after #7 and before wider rollout. |
| [#9](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/9) | P1 | P1 09.1 09.1a 08.3 | PR #24 passed CI. Local 6 GiB transfer only. Check actual deployment in #17. |
| [#26](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/26) | P1 | 14.1 14.2 | Verify library integration after PR #5. |
| [#27](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/27) | P1 | 15.2 | Verify nested playback after PR #5. |
| [#28](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/28) | P1 | UX.5 12.1 12.2 12.3 13.1 13.2 15.1 15.2 | Combine offline authoring, provider choice and cost-aware sharing after #12, #15 and #27. |
| [#31](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/31) | P1 | Release | Verify fresh and upgraded courses before a release. Record published evidence separately. |
| [#13](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/13) | P2 | 05.2 | Needs authorized Canva test environment. Verify failure and offline replay. |
| [#14](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/14) | P2 | 06.2 | Independent synthetic defect checks can start before live provider evaluation. |
| [#15](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/15) | P2 | 12.1 12.1a 12.2 | After PR #6, extend beyond text probes to controlled code and vision tasks. |
| [#16](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/16) | P2 | P1 16.1 16.1a | After PRs #5 and #6, verify selective rebuilding and learner history. |
| [#19](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/19) | P2 | ED.2 ED.3 ED.2–3 ED.3a ED.8 | Needs independent technical and teaching reviews, reuse evidence and measured data. |
| [#29](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/29) | P2 | UX.6 | Bundle reusable examples. Base editor decisions on #18 and #19. |
| [#20](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/20) | P3 | ED.4 ED.4a ED.7 | Begin with synthetic events after PR #6. Require privacy review, calibration and transfer evidence before wider use. |
| [#21](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/21) | P3 | ED.6 | Needs reviewed materials, study approval and participants. |
| [#30](https://github.com/Mohamed-Elsherbiny/manim-course-kit/issues/30) | Archive | P0.1 P0.2 P0.3a P0.3b UX.1 UX.4 04.1 04.2 04.3 04.4 04.5 04.6 05.1 05.3 05.4 05.5 05.6 06.1 06.3 06.4 06.5 07.1 07.2 07.3 07.4 07.5 08.1 08.2 08.3 08.4 10.1 10.2 10.3 12.3 13.1 14.2 15.1 | All 40 checked items on main at d33e5c3. The closed import preserves scope and does not certify later rollout. |
