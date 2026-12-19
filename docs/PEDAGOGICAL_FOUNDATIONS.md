# Pedagogical foundations for Course Kit

[Development roadmap](../ROADMAP.md) · [Implementation checkpoint](progress.md) · [Scientific conventions](science.md)

Course Kit helps instructors turn teaching material into editable lessons that connect an explanation, a numerical experiment and independent practice. An instructor should be able to change a model, identify affected material and review the revised lesson. A learner should be able to explain a result and apply it to a new case.

## What the survey supports

[Rossiter et al., survey of control education resources](https://doi.org/10.1016/j.ifacsc.2026.100461) motivates the design below. Section numbers refer to the supplied article. The survey reviews selected initiatives. It provides no evaluation of Course Kit and cannot establish novelty. The status column reflects repository documentation on 19 December 2026. A checked roadmap task records branch evidence only.

| Survey theme | Documented foundation | Evidence still needed |
| --- | --- | --- |
| §2, laboratory access | Courses supply experiments and data. Shared scientific helpers support simulation. | Show what transfers to measured data. Test remote or take-home hardware separately. |
| §3, engagement | Instructors can combine animations, predictions and discussion. | Try a short robot puzzle with a counterexample. Score the explanation separately from enjoyment. |
| §4, self-regulation | Chapter prerequisites, knowledge checks and progress summaries exist. Tasks 07.3–07.4 record rubric and cohort support. | Show that learners choose useful practice and teachers act on misconceptions. Personalised recommendations remain proposed. |
| §5, Control101 | Browser Python exercises, tests and notebook export support independent coding. | Ask learners to implement the method on unseen data without starter hints. |
| §6, interactive tools | The default sequence is Predict → Watch → Explore → Reflect. Authors can choose other strategies. | Inspect each activity for linked views, explicit explanations and independent verification. |
| §7, video | Narrated Manim scenes, captions and teacher slides support replay and classroom discussion. | Test comprehension with sound off, keyboard access and a text alternative for essential graphics. |
| §§8–9, AI | Studio supports reviewable revisions. The factory checks generated files and code. Task 07.2 records grounded tutoring. | Audit mathematical claims, uncertain answers and solution disclosure. The survey’s NotebookLM example is illustrative, without a comparative benchmark. |
| §10, reuse | Editable course repositories and exports provide a starting point. | Have a second instructor adapt a lesson with clear rights and rebuild it independently. |

The stable 1.0 core covers local workflows. Hosted rollout and live provider checks remain experimental under 1.1. The robot demo still needs its own P0.3c rehearsal. An accessible guest page establishes only guest access. See the [robot checklist](../examples/classroom/README.md).

## Design a lesson around one decision

Adapt the [learning-card methodology](https://doi.org/10.1109/MCS.2015.2495092) and [interactive control examples](https://doi.org/10.1007/978-3-031-09920-5). Give each activity one question, a short explanation, a worked example and a guided experiment. Use worked examples for unfamiliar procedures, inquiry for competing hypotheses and projects for integrated design. Record why the strategy suits the objective. Keep the existing default.

**Example for the estimation course.** Can a learner distinguish changing the filter’s assumed measurement variance from changing the physical sensor noise?

1. **Predict.** Hold the measurement record, initial state and process variance fixed. Ask how increasing assumed R changes the first correction. Record the reasoning before revealing the plot.
2. **Watch.** For a scalar direct measurement with positive prior variance P, show K = P / (P + R). With P = 1, moving R from 1 to 4 reduces K from 0.5 to 0.2.
3. **Explore.** Replay the same samples. Link gain, state estimate and measurement plots. Compare smoothing and lag during a manoeuvre. Then change actual noise in a separate trial.
4. **Reflect.** Ask why the measurements stayed identical in the first trial. A learner who says the sensor improved should replay both traces and explain what changed.
5. **Verify and transfer.** Compute the first update by hand, implement it in Python and test an unfamiliar record. Score the calculation and explanation separately. A smoother trace alone does not establish lower error.

Keep the algorithm and data in the course repository. Share units, assumptions, parameters and a reproducible fixture across animation, lab and exercise. Compare each output with an independently calculated reference. Change one parameter and check that stale media are identified. A common implementation can repeat the same error everywhere.

## Review a reusable activity

Proposed optional metadata for a course-side pilot follows. This example does not change the engine schema. Reuse existing chapter IDs, sources and prerequisites. Keep earlier courses readable without migration.

| Field | Example or rule |
| --- | --- |
| Objective and concept | Explain the impact of assumed sensor variance on gain |
| Task type | Using for a numerical update, explaining for a causal argument. Score mixed tasks in two parts. |
| Difficulty and prerequisites | Introductory after covariance and scalar updates. Revisit difficulty using observed responses. |
| Evidence and misconception | Written explanation and predicted gain. Distinguish model assumptions from physical noise. |
| Source and rights | Record the source location, author, permitted reuse and any excluded assets. |
| Review | Start as draft. Record technical and teaching reviewers, revision and unresolved issues. Reopen review when relevant inputs change. |

Separate four decisions before reporting results.

- **Software.** Validate fields, render, run exercises and check captions, offline access and exports.
- **Mathematics.** Check units, limiting cases, model assumptions and independent reference values. For control examples inspect stability, noise and actuator limits where relevant.
- **Teaching.** Have a subject expert review the prompt, distractors, hints, acceptable explanations and feedback. Record substantive AI assistance and corrections. Test a missing source and a request for a restricted answer. Keep human grading authority and an AI-free route.
- **Learning.** Measure independent performance and transfer. A passing build, favourable survey or completed video cannot establish mastery.

## Close both feedback loops

For students, show the answer behind a recommendation, a prerequisite to revisit and a choice to continue. For teachers, show aggregated errors with denominators, missing responses and a suggested discussion. Check ambiguous items before attributing errors to learners. Reassess with a different example after the intervention.

Start with synthetic events. Require appropriate institutional review and a documented participation, access, retention and deletion plan before collecting research data. Separate research participation from grades. Minimise identifiers, suppress small groups and test isolation across courses. Preserve anonymous offline practice. Publish only approved aggregates or synthetic fixtures.

For later research, represent latent knowledge as x, activity as u and observable evidence as y. A candidate model is x(k+1) = f(x(k), u(k)) + w(k), with y(k) = h(x(k), u(k)) + v(k). Separate conceptual, computational and experimental skills only if the assessment distinguishes them. Compare a prerequisite rule with Bayesian knowledge tracing or item response models before considering more complex filters. Split evaluation by learner and time, report calibration and uncertainty, and abstain with sparse evidence. Test whether recommendations improve transfer beyond the rule. Keep instructor override and learner choice.

## Evaluation and publication plan

**Study A — author effort.** Reuse UX.2 and the separate classroom publishing trial as feasibility checks. For a comparative study, counterbalance equivalent six-chapter creation and update tasks across conventional and Course Kit workflows. Record setup, active editing, rendering, corrections, help, cost and independent quality ratings. Compare paired time differences alongside errors. Report failed attempts. Five instructor trials cannot establish general effectiveness.

**Study B — learning.** Start with system identification, replicate with state estimation and test transfer using the robot. Match objectives, practice time, assessment and instructor support. Compare A, conventional notes and exercises, B, the same material plus narrated animations, and C, the guided course with prediction, simulation, coding and reflection. B versus A estimates the multimedia contribution. C versus B tests the guided package as a whole.

Predefine a primary outcome such as an unseen explanation scored blind on a common rubric. Use a pre-test, immediate post-test and delayed task after two weeks. Track coding, retention, engagement and workload separately. Plan sample size around a meaningful effect, randomise where feasible, account for class clustering and baseline differences, and report attrition, effect sizes and confidence intervals. Describe nonrandom results as associations. Use the [LCSD evaluation](https://doi.org/10.1109/ACCESS.2020.3023910) as a methodological comparator.

**Study C — adaptive learning.** Run offline prediction checks first. Compare optional recommendations against fixed guidance prospectively only after privacy and calibration review. Measure delayed transfer and inappropriate recommendations. Retain fixed guidance if benefits remain unclear.

Prepare three independent outputs as evidence permits. A framework paper for IFAC ACE or IBCE needs a reproducible release, comparison with [Control101](https://doi.org/10.1016/j.ejcon.2024.101041) and an instructor study. An education paper needs Study B outcomes. A knowledge estimation paper needs Study C evidence. Update the literature review before claiming novelty. Include limitations and null findings.

For dissemination, package one editable lesson with a source manifest, captions, notebook, instructor notes and small synthetic dataset. Specify software and teaching-material licences separately. Consider Creative Commons for original teaching assets where rights permit. Explore [IFAC TC 9.4](https://tc.ifac-control.org/9/4/repository), [Resourcium](https://resourcium.org/) and [Exerplaza](https://exerplaza.com/) for sharing or metadata exchange. Verify compatibility before promising integration. These are prospective channels, with no partnership assumed.
