# Development checkpoint

[Roadmap](../ROADMAP.md) · Working branch `develop` · Baseline 0.3.0

## Resume here

**Independent work on PR #6.** [Guided controls and publishing checks](independent-tools.md) can be tested separately from the PR #5 pilot. A local size-only trial with two sparse 3 GiB files returned 6,442,450,944 bytes and flagged both absent caption and timing pairs. No large files were uploaded. Synthetic ratings exercised the practice and group prompts. Rehearse a real course with rendered media before claiming synchronized classroom use. Keep the existing P0.3c sequence.

**19 December · Guest and education checks.** Continue with P0.3c. The public robot chapter played in Chrome (16.53 seconds) with a loaded caption track in showing mode. The read-only staging count was zero confirmed users. Keyboard seeking moved the paused playhead from 16.53 to 16.37 seconds, then Home returned to zero and Right advanced to 0.165 seconds. Exact deployment revision, private access, restart and restore remain unverified.

[Chrome build on 9b3436d](https://github.com/Mohamed-Elsherbiny/manim-course-kit/actions/runs/50541483956/job/155950103653) passed bundled and separate HTTPS media under nested paths, including a seek into the second caption, missing-video transcript fallback and export refusal after a 404. This uses synthetic media and loopback servers. The first attempt reused a cached TLS opener. The retest pins a temporary certificate in the test process. See [static publishing](guided.md). A production CDN and large-course migration are separate checks.

[Learning cards](../examples/learning_cards/README.md) include a motor gain task and a robot measurement update. Notebook arithmetic, the cached artwork revision test and [pilot scoring](pilot.md) were checked locally with synthetic examples. Human review and live Canva are outstanding.

**19 December 2026 · P0.3c partial hosted rehearsal (blocked on confirmed test accounts)** —
Repository main at [d33e5c3](https://github.com/Mohamed-Elsherbiny/manim-course-kit/commit/d33e5c3edcb99532538eaf34c61171dae0563d9e);
[CI passed](https://github.com/Mohamed-Elsherbiny/manim-course-kit/actions/runs/50487148264) on that commit.
The [public robot app](https://course-kit-robot-demo.streamlit.app) opened without sign-in in Chrome.
This is the repository revision inspected, not a confirmed deployed revision.

| Hosted check | Evidence / result |
| --- | --- |
| Guest startup and media | Pass: opened S01; native video played to 16.53 s; Home/End seeking reached 0 and 16.53 s; caption track readyState 2 (loaded), mode showing; transcript and practice visible. |
| Guest / teacher distinction | Pass for UI: Teacher display explicitly says it is not access control; private review remained behind dedicated test-account sign-in. Returned to guest learner mode. |
| Teacher animated slides | Observed error: “The video could not be loaded” in the teacher iframe. Learner video worked. Reproduced twice. The teacher iframe requested root `/media/...`; the working learner video requested `/~/+/media/...`. Candidate patch keeps the unprefixed teacher URL relative, with a regression test for root, Cloud mount and configured base. CI and hosted retest pending. The example's engine pin still needs a reviewed update after CI. |
| Deployed revision | Open: no exact deployed commit displayed in the inspected app. The example requirements pin the engine separately. Confirm app branch and deployment in the owner dashboard. |
| Staging preflight | Healthy; all five public tables have RLS enabled; three schema-version rows; zero Auth accounts, members, work, feedback and progress. Reviewed scoped policies; the security advisor returned only an informational no-policy finding on the schema-version table. This is inspection, not an authenticated isolation test. |
| Private account and enrollment | Blocked: no confirmed teacher or learner accounts. Owner will create and confirm three dedicated accounts privately. |
| Submissions, feedback, isolation, sign-out, restart, restore | Not run. Require confirmed test accounts, then synthetic records and an isolated restore destination. Do not mark the milestone complete. |

No database writes, app restart, production changes, paid services or deployment changes were made. A candidate teacher-media code fix and regression test are on the PR branch only.
Next: privately provision and confirm the teacher matching the existing reservation and two learners;
use secure browser sign-in, test pre-enrollment denial, enroll both, submit and save completion as A,
return feedback as teacher, test B's isolation, sign out, restart staging and restore to a separate
compatible database. Recheck guest mode and the teacher media issue. Do not commit credentials or
account identifiers.

**19 December 2026 · Pilot plan** — [Start with P0.3c](../ROADMAP.md#1-verify-the-hosted-robot-lesson-first).
CI passed on [a6838b7](https://github.com/Mohamed-Elsherbiny/manim-course-kit/commit/a6838b7b9ab93700b601792cfb3f492b8f27c1cc).
Check the deployed revision and confirmed staging accounts first. Record guest access, enrollment,
learner isolation, feedback, restart and isolated restore separately. In parallel, prepare clean
Windows and macOS trials. The five-instructor targets are proposed measures. No new hosted or
instructor results were recorded in this planning update.

**19 December 2026 · P0.3b** — The [robot classroom](../examples/classroom/README.md) now supports private test accounts through Supabase Auth and row-level access rules alongside the public lesson. The private teacher reservation stays in the test database. Next run P0.3c with confirmed test users. Keep production separate.

**19 December 2026 · PDF to classroom.** Standard Quick lesson upgrade and local rehearsal are available in Studio. Seventeen focused tests passed. A disposable robot lesson passed real uv lock, cloud export and local Git checks. Next verify [private settings and hosted deployment](classroom.md) on staging. No hosted database changes, login checks or recovery trial have been performed in this step.

**2026-12-18 · Setup, artwork and static export** — Added loopback model inventory and an
optional Copilot model choice. Ten focused tests passed. Verified selective rerendering and
[a separate test media origin](guided.md#independent-media-origin-and-selective-renders).
No public site or production classroom changed. Next check a staging deployment and the
native desktop launchers. See the [open tasks](../ROADMAP.md) for provider and pilot checks.

**2026-12-18 · UX.4 and 20.1** — The guided draft now shows changes scene by scene before
acceptance, supports undo and restores downloaded scripts after a session restart. Nine focused
tests passed. The [local React comparison](../experiments/studio/README.md) found faster scene
insertion in the smaller prototype. The teacher comparison remains open. See the [CI run for
the preceding guided build](https://github.com/Mohamed-Elsherbiny/manim-course-kit/actions/runs/50255414478).

**2026-12-18 · [Guided course rehearsal](guided.md)** — Verified 12.3 with a local Qwen GGUF,
manual edits, a failed render, recovery and two narrated sample lessons. Eight focused tests passed.
A repeat voice run was stopped over telemetry. Continue with the remaining checks in the guide.
The static site and guided Studio use the existing course schema and artifact checks.

**2026-12-18 · Teacher experience preview** — UX.1 and the first part of UX.2 are on PR #2.
The standalone exercise, approval boundary and isolated factory launch passed three focused tests
using a simulated process. A Chromium check exercised the offline download, answer reveal,
file upload and unavailable-provider state. The first Ubuntu run exposed seven failures when
the new sidebar toggle displaced the editing control. Replaced that toggle with a keyed button
and added a return-to-course test. The launchers still need native Windows and macOS checks.
Next verify a signed-in build from a lecture PDF and measure time to
an editable lesson. The generated outline still needs a review step before rendering. Continue the
hosted checks below independently.

**[Stable core v1.0.0](https://github.com/Mohamed-Elsherbiny/manim-course-kit/releases/tag/v1.0.0)** · Published on GitHub on 2026-12-17 from [8daffc4](https://github.com/Mohamed-Elsherbiny/manim-course-kit/commit/8daffc48cc0a7bbdfb95715407cd6268d34a3dce). [Release workflow](https://github.com/Mohamed-Elsherbiny/manim-course-kit/actions/runs/50172710303) · [Install and upgrade](v1.md). PyPI and production remain unchanged.

The release tag matches the tested commit. Both published digests matched an independent local build. The release includes SHA256SUMS.

- Wheel SHA-256 `9002aa55f7a19f554b5e1903f299f963be55f383199126b8e06369f5f856ff3a`
- Source archive SHA-256 `431cd9805a84d1dba7db6d2849956abd0959247d3b55e68ab2973b8189e7c617`

**1.1 experimental** · Begin with 04.7 on an isolated hosted course. The supplied link reached a Community Cloud access screen. Verify startup, playback, account mapping, reviewer isolation and rollback with synthetic accounts. Continue 05.2 with authorized Canva REST jobs and 06.2 with a general vision endpoint and approved budget. Complete 09.1 and 10.4 with the hosted revision and a second course. See the [roadmap](../ROADMAP.md) and [migration guide](classroom-migration.md).

## Previous candidate

[1.0.0rc1](https://github.com/Mohamed-Elsherbiny/manim-course-kit/releases/tag/v1.0.0rc1) · 2026-12-17 · [17d7203](https://github.com/Mohamed-Elsherbiny/manim-course-kit/commit/17d720380ddaff4f679b1b8b1285c88da47aaa27) · [Release CI](https://github.com/Mohamed-Elsherbiny/manim-course-kit/actions/runs/50157903169)

GitHub prerelease only. The stable PyPI channel and production course remain unchanged. The tag points to the tested commit. Use the wheel and SHA256SUMS attached to that release. Wheel SHA256 is `58addc0d0b3f8a77c7f54cf82d0afebf25d9f0dcd9e1452016a31ddf3bf412d4`.

## History

- 2026-12-17 · 10.3 Published stable core v1.0.0 after seven passing jobs. Ubuntu passed 377 tests with one skip and Windows passed 373 with five skips. Both reported 12 warnings. Reinstalled the wheel in a separate Python 3.12.16 environment, checked migration and recovery in 1.39 seconds, switched two generated courses and verified the v1.0.0 Git pin. Resume at 04.7 for 1.1.

- 2026-12-17 · Owner approved the tested core for GitHub and deferred hosted and provider verification to 1.1. Generated courses now use the stable GitHub tag. Release automation waits for all seven test jobs. Local regression checks passed 29 tests.


- 2026-12-17 · 05.5 Verified 12 draft renders and 354 samples. Repeating the first pair at the same caption boundary showed 22 findings on each side. Unified the default geometry and added a regression test. Local tests passed 36 with four PostgreSQL tests reserved for CI. 07.5 [Seven CI jobs passed](https://github.com/Mohamed-Elsherbiny/manim-course-kit/actions/runs/50168018468), including real Supabase Auth delivery to a temporary mailbox, expiry, logout and reviewer isolation.


- 2026-12-17 · 07.5 The stack started, but the mailbox reader failed on an unexpected message. Match the configured subject and read both MIME alternatives. Pin CLI 2.75.0 with its inbucket setting after latest resolution hit a rate limit.

- 2026-12-17 · 04.7 Added a separate instructor CSV with answers and latest feedback. Twelve classroom tests passed. 07.5 Updated the local SMTP configuration after the CLI rejected the old inbucket section.

- 2026-12-17 · 04.7 Private rehearsal passed on both the original and RC1 wheel. Verified six MP4s, 59 cues, original browser editor flow, captions and seek. Two disposable PostgreSQL databases preserved 24 synthetic submissions and 12 comments with matching CSV identities and feedback, access isolation and unchanged rollback source. Deployment still needs hosted checks. 10.2 [All six jobs passed](https://github.com/Mohamed-Elsherbiny/manim-course-kit/actions/runs/50165567866), including guest revision, playback, captions and seek. Upgraded example took 8.07 s and retained three small-type flags during cue three. Added an isolated Supabase email test for 07.5. Verify the staging job before closing it.

- 2026-12-17 · 08.3 Real Moodle 4.5 File resource import passed twice with the generated ZIP. [Evidence](distribution.md#moodle-import-evidence). PostgreSQL health probe now names the test role. 09.1 Guest rehearsal timed out on a repeated chapter title. Scoped the action to the sidebar. The reference repository lists only main and shows URL placeholders in docs/deployment.md. No separate staging URL was found.

- 2026-12-17 · 09.1 and 10.2. [Upgraded Manim template](https://github.com/Mohamed-Elsherbiny/manim-course-kit/actions/runs/50164427961) rendered in 11.06 seconds including checks, 12 frames and three warnings. Added detailed findings, a 60-second draft budget and a guest browser rehearsal against a real temporary Streamlit server. Hosted identity, provider and rollback tests still need staging.

- 2026-12-17 · 08.3 Added a disposable Moodle 4.5 File resource import check with synthetic video, captions and checksums. Local ZIP integrity passed. Confirm the Moodle CI result before closing the export check.

- 2026-12-17 · 10.1 [v1 compatibility baseline](COMPATIBILITY_CONTRACT.md#frozen-v1-entry-points) pinned 359 command, schema and Python interface records. 121 targeted tests passed. A real Copier upgrade from v0.3.0 retained a customized README, lesson and local notes. Added the upgraded reference render to Linux CI for 10.2. Verify CI before relying on the render.

- 2026-12-17 · 06.2 and 06.4 [Teaching review benchmark](quality.md#reproduce-the-numerical-review-check). Both local and compatible endpoint runs detected 0.96 versus 0.69 and a geometry overlap, cleared the correction and logged a deliberate 404. Preserved hash-addressed samples and fixed comparison across reordered cues. Seven targeted tests passed. No external model or paid account was used.

- 2026-12-17 · Published GitHub prerelease v1.0.0rc1. Release run passed Ubuntu (372 passed, one skipped), Windows (368 passed, five skipped), Chrome keyboard playback, clean wheel, SQLite recovery and two generated courses. Both suites reported 11 warnings. Verified tag and three assets. Clean local wheel rehearsal took 1.30 s then 0.83, 0.78 and 0.80 s on repeated runs. No paid calls. The reference app still redirected signed-out viewers to an access screen. Resume at 04.7 with authorized staging access. Do not republish the same tag.

- 2026-12-17 · Prepared [1.0.0rc1](rc1.md) with public storage profiles, a handouts extra and generated courses pinned to the candidate tag. The release branch runs both OS suites, wheel, browser and catalog checks before GitHub prerelease publication. Verify the release assets and tag on GitHub. Leave the stable channel and production unchanged until the open checks pass.

- 2026-12-17 · 10.4 Installed Copier and Plotly after the clean runtime check. Generated two temporary courses from the packaged template, initialized Cloud profiles, verified that incomplete courses fail preflight and switched between both S01 chapters in the guest catalog. Added the rehearsal to CI. Hosted publication, classroom and rollback remain open.

- 2026-12-17 · 07.1, 08.2, 10.2. [CI run](https://github.com/Mohamed-Elsherbiny/manim-course-kit/actions/runs/50144610267) at 49dd579 passed Linux (370 passed, one skip), Windows (366 passed, five skips), clean wheel and a dedicated Chrome test for keyboard hints, resume, replay and captions. Both test jobs reported ten warnings. Paired English and French Kalman lessons passed terminology, timing, WebVTT and experiment checks. Changing the English objective invalidated review. Reverting restored it. Added video, timing and caption digests and rechecked both editions. Continue with 08.3 storage and Moodle evidence while awaiting the earlier staging checks.

- 2026-12-17 · 10.1–10.4 Manifest dry run, backup, guarded restore, extension and CLI contract checks, wheel smoke script and operator guide. 96 isolated tests passed with one browser skip. Chromium download returned 403. A clean Python 3.12.16 install of the development wheel passed the fixture in 1.24 s, restored synthetic SQLite progress, loaded Kalman metrics (0.69, 28.15 m, 1.66 m) and passed deploy check. GitHub CI passed Windows, Linux and build on 85cf185. No stable freeze, production changes or tag.

- 2026-12-17 · 09.1 Added [guest smoke and SQLite recovery](streamlit-cloud.md#verify-a-guest-revision-and-rehearse-recovery). Verified recovery to a separate file and rejection of wrong hashes and existing targets. 136 targeted checks passed after fixing an import-order dependency. No known-good hosted revision recorded.

- 2026-12-17 · 08.1–08.3 [Distribution](distribution.md). Seven export and registry tests passed. Kalman export produced seven slides and PDF pages, a revision sheet, exercise files and a ZIP that passed integrity checks. Fixed documentation formatting caught by CI. Two full language renders, translated labels, storage providers and Moodle import still need verification.

- 2026-12-17 · 07.1–07.4 [Learning and feedback](learning.md). 46 isolated tests passed including app, numeric thresholds, instructor access and cohort isolation. Predictions use a separate opt-in player. Chromium binary missing. Run the keyboard test with KIT_BROWSER_VIDEO and Playwright installed. 07.5 awaits staging.

- 2026-12-17 · 06.2–06.4 Studio evidence, voice/speed/pronunciation controls and scene time estimates. One storyboard edit triggered one final render and reused five files. H.264 1080p30, four captions, 12 samples, two review flags. 33 isolated tests passed including simulated local and compatible review, failure and reservation limits. Live vision model evaluation, billing and numerical defect recognition remain unverified.

- 2026-12-17 · 06.1 [Visual checks](quality.md) with 12 real Kalman evidence frames, one pace warning and a possible crossfade overlap. 22 isolated tests passed including seeded layout defects. Baseline test result collection rejected for unexpected telemetry. Use offline local checks and CI.

- 2026-12-17 · 05.5 Added course-kit benchmark and scene timing. Measured two Kalman draft variants with matching playback duration and experiment metadata. Verified six reference scripts, 59 cues, six WebVTT tracks, slides and fingerprints. Full paired rendering blocked at S01 MathTex. The copy has no audio or packaged videos and some source hashes differ. Full suite 353 passed, four socket skips and ten Copier warnings. Ruff passed.

- 2026-12-17 · 05.4 [Scientific primitives](science.md). Checked distributions, bands, singular contours, unit conversions, sensor bearings, scaled axes and experiment changes. Instantiated Manim paths, matrix and block chain. Radar and robot fingerprints matched the reference helpers. A draft Kalman render and Streamlit AppTest agreed on the default experiment with gain 0.69, position 28.15 m and standard deviation 1.66 m. Full suite 352 passed, four socket skips and ten Copier warnings. Ruff passed.

- 2026-12-17 · 05.3 Completed local SVG and timed MP4 composition. Real draft test combined a cached PNG, SVG circle and a moving two-second test clip with a six-second hold window. Corrected fade stacking and checked frames at 0.6, 1.6, 3 and 5 seconds. Cue two and slide two began at 6 s, WebVTT matched. Full suite 348 passed, four socket skips and ten Copier warnings. Ruff passed.

- 2026-12-17 · 05.3 PNG layers, Studio review receipts and selective rebuilds. The Kalman pilot rendered with a Canva opener and three native Manim cues. Final H.264 video 1920 × 1080 at 30 fps, 30.833 s, AAC, four cues, matching WebVTT and four teacher slides. Reviewed frames and moved the takeaway above the caption area. Media plan current. Full suite 346 passed, four socket skips and ten Copier warnings. Ruff passed. SVG and timed video layers remain.

- 2026-12-17 · 05.2 [Provider sync](canva.md) and offline resolution for Canva, local and generated art. Canva connector confirmed the pilot page dimensions. Validated the cached 596 × 336 PNG with one hybrid and three native cues. Tested bounded polling, denied access, corrupt downloads, revision caching, template fields and offline replay with simulated API responses. No REST token available for live jobs. Ruff passed. Full suite 344 passed, four socket skips and ten Copier warnings.

- 2026-12-17 · 05.1 [Storyboards](storyboards.md) and style version 1. Validated the four-cue Kalman copy before and after initialization. Tests cover compatibility, preserved edits, cue order, dimensions, data sources and caption clearance. Full suite 341 passed, four socket skips and ten Copier warnings. Ruff passed. Prior publication CI passed both platforms and wheel build.

- 2026-12-17 · 09.1 [Reviewed publication](streamlit-cloud.md#publish-updates-to-a-connected-branch) for single courses and catalogs. A disposable Git remote verified preview, stale approval rejection, push, revision check, reverts restoring the original tree and detection of a removed private file in outgoing history. Catalog checks detected missing and uncommitted second-course assets. Full suite 325 passed, four socket skips and ten Copier warnings. Ruff passed. Catalog commit passed Ubuntu, Windows and wheel build. No live course push, hosted verification or database rollback.

- 2026-12-17 · 08.4 [Shared catalog](catalog.md) with manifest, guest, signed-in and enrolled access, a shared login and per-course reviewer checks. AppTest covered duplicate chapter IDs, feedback, submissions, revocation, navigation and email session expiry. Concurrent contexts resolved independent media paths. Ruff passed. Full suite 323 passed, four socket skips and ten Copier warnings. The preceding email commit passed both CI platforms and wheel build. No hosted catalog deployed.

- 2026-12-17 · 07.5 Experimental Supabase email provider, CLI and Studio settings. Simulated Streamlit sign-in, failed code, expiry, logout, learner and reviewer tests passed. Full suite 318 passed, four socket skips and ten Copier warnings. Ruff passed. No messages sent or live services changed. Wizard commit passed both CI platforms and wheel build. Database commit passed Ubuntu and wheel build. Check Windows and the newest CI run.

- 2026-12-17 · 06.5 Added [database preview and initialization](classroom.md) to the deployment workstream. Tested callback and placeholder rejection, redacted errors, SQLite preview, repeat application and rollback. Full suite 315 passed, four socket skips and ten Copier warnings. Ruff passed. The preceding wizard commit passed Ubuntu CI and wheel build. Check this commit on both platforms. Hosted database verification still belongs to 04.7. Next deployment item is 07.5 with synthetic accounts and a staging email provider.

- 2026-12-17 · Approved deployment workstream. A second signed-out attempt reached the same Streamlit access page. While 04.7 awaits staging, added the 05.6 Studio Publish tab and scheduled database setup, optional email codes, a shared catalog, publishing and rollback through 1.0. Streamlit AppTest verified read-only controls, stale previews, file approval, classroom configuration and course switching. Ruff passed. Full suite 314 passed, four socket skips and ten Copier warnings. No production changes.

- 2026-12-17 · 04.7 [guided deployment](streamlit-cloud.md). Added `course-kit deploy guide` for guest courses and `--classroom APP_URL` for a course-specific Google callback and settings example. Tested ignored videos, local commits, configuration parsing and invalid domains. Full suite passed with 313 tests, four PostgreSQL socket skips and ten Copier warnings. Ruff and formatting passed. The hosted access screen appeared before the course loaded, so playback and account flows remain unverified. No live changes.

- 2026-12-16 · 04.7 local rehearsal. Six validated chapters, six passing exercise checks, six interactive lab runs, 59 matching cue IDs and six VTT headers. Added a transactional legacy importer with synthetic migration tests. Full suite including importer 311 passed, four PostgreSQL socket tests skipped, ten Copier warnings. Ruff, formatting and lock checks passed. Hosted URL absent from the deployment guide. GitHub binary download failed for the first MP4.
- 2026-12-16 · 04.6 Added [offline Canva PNG import](canva.md). The Kalman pilot rendered through the importer in 30.733 s of video with four cues. The planner detected one affected chapter after a manifest edit. Tests verified same-file reuse, selective replacement, invalid PNGs and corruption.
- 2026-12-16 · 04.5 Added instructor filters, feedback revisions, gradebook, cohorts, deadlines, rubrics and opt-in completion persistence. Classroom and shell tests passed (42 passed, 4 socket skips). AppTest verified feedback and completion across sessions. Apply database migrations before using this revision.
- 2026-12-16 · 04.4 Added confirmed code and reflection snapshots, question hashes, retries and My submissions. Classroom, exercise and app tests passed (48 passed, 3 PostgreSQL socket skips). AppTest verified an edited reflection retained the preview on reload. Live browser editor and hosted account checks remain in 04.7.
- 2026-12-16 · 04.3 Implemented [classroom identity and storage](classroom.md). Ruff and the suite passed with two PostgreSQL socket tests skipped by sandbox. SQLite isolation, rollback and guest tests passed. PostgreSQL single-user SQL verified the schema and rollback. Linux CI includes pgserver. Live Google login, Supabase and legacy data migration remain unverified.
- 2026-12-16 · 04.2 implemented. [Deployment profile](streamlit-cloud.md) uses uv export with default groups excluded. The factory relies on default dev/render groups for uv run, so local defaults are preserved. Five deployment tests, Ruff and the full suite passed. A standalone Kalman pilot with kit 0.3.0 and a render default group passed prepare/check and started via AppTest in a clean Python 3.12 runtime without cairo, manim or torch. Hosted verification remains in 04.7.
- 2026-12-16 · 04.1 implemented on the PR branch. See [UI hooks](ui-hooks.md). Ruff, git diff --check and the full pytest suite passed on Python 3.12 with a temporary directory outside the checkout. Copier warned about the working tree. A temporary adapter using the reference submission modules rendered guest navigation, the editor component and written reflection in Streamlit AppTest on a fixture course. Full reference clone required authentication. Live login, browser submission and database checks remain in 04.3–04.7. No release or live migration.
- 2026-12-16 · Planning checkpoint. Compared the engine template with the RLS course. Prioritize UI extension points and runtime packaging. No milestone released.

## Ticket ledger · 19 December 2026

[Priority queue](../ROADMAP.md#ticket-queue-and-evidence) reconciled with 22 issues. #11 awaits classroom testing. Four synthetic local tests passed for #25 in PR #33. Keep #7–#9 in review until their PRs merge.

The coverage check found no unmapped entries on main or in the three pending roadmap variants when paired with the index. It rejected a deliberately unmapped item. Continue with the first unblocked P0. Record the ticket, PR, verification and remaining work here when status changes.
