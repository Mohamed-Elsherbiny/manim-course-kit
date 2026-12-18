"""Course Studio views: course explorer (left), lesson workspace (center), assistant, build and jobs (right).

Every course is read through :mod:`course_kit.studio.data` with an explicit root. Opening a course and
browsing it writes nothing. Write controls (field and cue edits, AI requests, builds, job control,
starting the learner app) appear only when Studio was started with ``--edit`` *and* editing is
enabled for the course in the sidebar; each change is previewed and applied only by approving its
digest. Long work (renders, synthesis, agents) runs in the job worker, never in a rerun.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import streamlit as st

from course_kit.studio import data, learner
from course_kit.studio.launch import COURSES_ENV, EDIT_ENV

ss = st.session_state
ICONS = {"current": "🟢", "present": "🟡", "recording": "🟢", "stale": "🔴", "missing": "⚪", "invalid": "🔴"}
WORST = ("invalid", "stale", "missing", "present", "recording", "current")
OPERATIONS = {
    "agent_revision": "Revise this lesson",
    "agent_cue_rewrite": "Rewrite a narration cue",
    "agent_explain": "Explain validation problems",
    "agent_strategy": "Convert this part to a strategy",
    "factory_next_chapter": "Build the next outline chapter",
}


# --------------------------------------------------------------------------- course selection


def _slug(root: str) -> str:
    return hashlib.sha256(root.lower().encode()).hexdigest()[:10]


def edit_allowed() -> bool:
    return os.environ.get(EDIT_ENV, "") == "1"


def editing(root: str) -> bool:
    return edit_allowed() and bool(ss.get(f"studio_edit_{_slug(root)}"))


def configured_courses() -> list[str]:
    found = [c for c in os.environ.get(COURSES_ENV, "").split(os.pathsep) if c]
    return [*dict.fromkeys(found + ss.get("studio_added", []))]


def _open_folder() -> None:
    from course_kit.authoring import NotACourseError, course_root

    text = (ss.get("studio_open") or "").strip().strip('"')
    if not text:
        return
    try:
        root = str(course_root(text))
    except (NotACourseError, TypeError, OSError) as exc:
        ss["studio_open_error"] = str(exc)
        return
    ss["studio_open_error"] = ""
    ss.setdefault("studio_added", [])
    if root not in ss["studio_added"]:
        ss["studio_added"] = [*ss["studio_added"], root]
    ss["studio_course"] = root
    ss["studio_home"] = False


def _worst(statuses) -> str:
    present = {a.status for a in statuses}
    return next((s for s in WORST if s in present), "current")


def _toggle_home() -> None:
    ss["studio_home"] = not ss.get("studio_home", False)


def explorer() -> tuple[str | None, str | None]:
    sb = st.sidebar
    sb.markdown("### :material/edit_note: Course Studio")
    courses = configured_courses()
    if courses:
        if ss.get("studio_course") not in courses:
            ss["studio_course"] = courses[0]
        sb.selectbox("Course", courses, key="studio_course", format_func=lambda p: Path(p).name)
    with sb.expander("Open a course folder", expanded=not courses):
        st.text_input("Folder", key="studio_open", placeholder=r"C:\path\to\my_course")
        st.button("Open", key="studio_open_btn", on_click=_open_folder)
        if ss.get("studio_open_error"):
            st.error(ss["studio_open_error"])
    if courses:
        label = "Return to course" if ss.get("studio_home") else "Create a lesson"
        sb.button(label, key="studio_new", on_click=_toggle_home)
    if not courses or ss.get("studio_home"):
        from course_kit.studio.start import home

        home()
        return None, None
    root = ss["studio_course"]
    fp = data.fingerprint(Path(root))
    try:
        course = data.course(root, fp)
    except Exception as exc:  # an unreadable course.json must not break Studio
        st.error(f"{Path(root).name} cannot be opened: {exc}")
        return None, None
    project = data.project(root, fp)
    sb.markdown(f"**{course.title}**  \n`{course.course_id}` · language `{course.language}` · schema "
                f"{course.schema_version}")  # fmt: skip
    if project.environment.engine_source and not project.environment.engine_path_exists:
        sb.warning(f"The course's course-kit path does not exist: {project.environment.engine_source}")
    if edit_allowed():
        sb.toggle("Enable editing for this course", key=f"studio_edit_{_slug(root)}")
    else:
        sb.caption("Read-only (start with `course-kit studio --edit` to edit).")
    if sb.button("Refresh", key="studio_refresh", icon=":material/refresh:"):
        data.refresh()

    report = data.validation(root, fp)
    problems: dict[str, int] = {}
    for d in report.diagnostics:
        problems[d.chapter_id] = problems.get(d.chapter_id, 0) + 1
    statuses = data.chapter_artifacts(root, fp)
    lessons = data.lessons(root, fp)
    for part in course.parts:
        if part.error:
            sb.error(f"{part.part_id}: {part.error}")
    if not lessons:
        sb.warning("No lesson can be loaded.")
        return root, None
    ids = [lesson.chapter_id for lesson in lessons]
    if ss.get("studio_chapter") not in ids:
        ss["studio_chapter"] = ids[0]
    titles = {}
    for lesson in lessons:
        mark = ICONS.get(_worst(statuses[lesson.chapter_id].items), "") if lesson.chapter_id in statuses else ""
        warn = f" ⚠️{problems[lesson.chapter_id]}" if problems.get(lesson.chapter_id) else ""
        titles[lesson.chapter_id] = f"{mark} {lesson.part_id} · {lesson.chapter_id} {lesson.title}{warn}"
    sb.radio("Lessons", ids, key="studio_chapter", format_func=titles.get)
    if problems.get(""):
        sb.caption(f"⚠️ {problems['']} course-level validation problem(s)")
    sb.caption("🟢 current · 🟡 present (freshness unknown) · 🔴 stale · ⚪ missing · ⚠️ validation problems")
    return root, ss["studio_chapter"]


# --------------------------------------------------------------------------- proposals (field and cue edits)


def _show_proposal(root: str) -> None:
    held = ss.get("studio_proposal")
    if not held or held[0] != root:
        return
    proposal = held[1]
    from course_kit.authoring import ProposalRejected, StaleProposalError, apply_proposal

    with st.container(border=True):
        st.markdown(f"**Proposed change** to `{proposal.file_rel}`")
        if proposal.diff:
            st.code(proposal.diff, language="diff")
        for d in proposal.introduced:
            st.error(d.message)
        if proposal.resolved:
            st.success(f"Resolves {len(proposal.resolved)} existing problem(s).")
        if proposal.preexisting:
            st.caption(f"{len(proposal.preexisting)} problem(s) elsewhere in the course are unchanged.")
        changed = [i for i in proposal.impacts if i.changes]
        if changed:
            st.markdown("Generated files affected:")
            for i in changed:
                st.markdown(f"- {i.kind} `{i.path.name}`: {i.before} → **{i.after}** ({i.basis}) {i.detail}")
        for note in proposal.notes:
            st.caption(note)
        if proposal.follow_up:
            st.markdown(
                "Then rebuild (Build panel, or the commands): " + ", ".join(f"`{c}`" for c in proposal.follow_up)
            )
        cols = st.columns(2)
        label = f"Approve and apply {proposal.digest[:12]}"
        if cols[0].button(label, key="proposal_apply", type="primary", disabled=not (proposal.valid and editing(root))):
            try:
                result = apply_proposal(root, proposal, approve=proposal.digest)
            except StaleProposalError as exc:
                ss["studio_message"] = ("warning", f"The file changed since the preview; preview again. ({exc})")
            except ProposalRejected as exc:
                ss["studio_message"] = ("error", str(exc))
            else:
                state = "verified" if result.verified else "written but not verified: " + "; ".join(result.problems)
                ss["studio_message"] = ("success", f"Applied to {proposal.file_rel} ({state}).")
            ss.pop("studio_proposal", None)
            data.refresh()
            st.rerun()
        if cols[1].button("Discard", key="proposal_discard"):
            ss.pop("studio_proposal", None)
            st.rerun()


def _preview_field(root: str, target, value) -> None:
    from course_kit.authoring import ProposalTargetError, preview_field_edit

    try:
        ss["studio_proposal"] = (root, preview_field_edit(root, target, value))
    except (ProposalTargetError, ValueError) as exc:
        ss["studio_message"] = ("error", str(exc))


def _field_editor(root: str, target, current, *, kind: str, label: str) -> None:
    """A field's value; when editing, an editor and a Preview button (JSON for lists and objects)."""
    key = f"fe_{target.level}_{target.part_id}_{target.chapter_id}_{target.field}"
    if not editing(root):
        return
    if target.field == "strategy":
        from course_kit.content_schema import STRATEGIES

        st.selectbox(f"Edit {label}", STRATEGIES, index=STRATEGIES.index(current) if current in STRATEGIES else 0,
                     key=key, format_func=_strategy_label)  # fmt: skip
    elif kind == "str":
        widget = st.text_area if target.field in ("objective", "attribution") else st.text_input
        widget(f"Edit {label}", value=current if isinstance(current, str) else "", key=key)
    else:
        st.text_area(f"Edit {label} (JSON)", value=json.dumps(current, indent=2, ensure_ascii=False), key=key)
    if st.button(f"Preview {label} change", key=f"{key}_preview"):
        raw = ss.get(key)
        if kind != "str":
            try:
                raw = json.loads(raw)
            except ValueError as exc:
                ss["studio_message"] = ("error", f"{label}: not valid JSON ({exc})")
                st.rerun()
        _preview_field(root, target, raw)
        st.rerun()


# --------------------------------------------------------------------------- lesson workspace


def _question(q: dict) -> None:
    if not isinstance(q, dict):
        st.write(q)
        return
    st.markdown(f"**{q.get('question', '')}**")
    for i, option in enumerate(q.get("options", [])):
        mark = " ✅" if q.get("correct") == i else ""
        st.markdown(f"{chr(65 + i)}. {option}{mark}")
    for key in ("feedback", "explanation"):
        if q.get(key):
            st.caption(f"{key}: {q[key]}")


def _strategy_label(strategy_id: str) -> str:
    from course_kit.content_schema import STRATEGY_SPECS

    spec = STRATEGY_SPECS.get(strategy_id)
    return f"{strategy_id} — {spec.name}" if spec else strategy_id


def _strategy_value(name: str, value) -> None:
    """A read-only view of one strategy field."""
    if name in ("explanation", "conclusion", "solution") and isinstance(value, dict):
        st.markdown(value.get("prompt", ""))
        st.caption(f"model answer: {value.get('model_answer', '')}")
        for criterion in value.get("criteria", []):
            st.caption(f"✓ {criterion}")
    elif name == "practice" and isinstance(value, list | tuple):
        for q in value:
            _question(q)
    elif name == "exercises" and isinstance(value, list | tuple):
        for ex in value:
            if not isinstance(ex, dict):
                st.write(ex)
                continue
            st.markdown(f"**{ex.get('title', '')}** (`{ex.get('id', '')}`)")
            st.markdown(ex.get("prompt", ""))
            for name_ in ("starter", "solution", "tests"):
                st.caption(name_)
                st.code(ex.get(name_, ""), language="python")
    elif name == "mastery" and isinstance(value, dict):
        st.caption(f"pass mark {value.get('threshold', 0.8):.0%} · remediation: {value.get('remediation', '')}")
        for q in value.get("questions", []):
            _question(q)
    else:
        st.json(value, expanded=True)


def tab_content(root: str, lesson) -> None:
    from course_kit import content_schema as schema
    from course_kit.authoring import FieldTarget
    from course_kit.authoring.project import STRATEGY_FIELDS

    def target(field):
        return FieldTarget("chapter", field, chapter_id=lesson.chapter_id)

    spec = schema.strategy(lesson.strategy)
    used = [f for step in spec.steps for f in step.fields]
    st.markdown(f"**Strategy:** {_strategy_label(lesson.strategy)} · **steps:** {' → '.join(lesson.steps)}")
    missing = [f for f in spec.chapter_fields if getattr(lesson, f) in ({}, ())]
    if missing:
        st.warning(f"This strategy needs {', '.join(missing)} in this chapter (see the Validation tab).")
    st.markdown(f"**Objective.** {lesson.objective}")
    _field_editor(root, target("title"), lesson.title, kind="str", label="title")
    _field_editor(root, target("objective"), lesson.objective, kind="str", label="objective")
    left, right = st.columns(2)
    for column, name in ((left, "prediction"), (right, "reflection")):
        value = getattr(lesson, name)
        if name not in used and not value:
            continue
        with column:
            st.markdown(f"**{name.capitalize()}**" + ("" if name in used else " (not used by this strategy)"))
            _question(value)
            _field_editor(root, target(name), value, kind="object", label=name)
    for name in sorted(STRATEGY_FIELDS, key=lambda f: (f not in used, used.index(f) if f in used else 0)):
        value = getattr(lesson, name)
        if name not in used and value in ({}, ()):
            continue
        note = " (not used by this strategy)" if name not in used else (" — missing" if name in missing else "")
        with st.expander(f"{name.replace('_', ' ').capitalize()}{note}", expanded=name in missing):
            st.caption(f"shape: {schema.SHAPES[name]}")
            if value not in ({}, ()):
                _strategy_value(name, value)
            kind = "list" if name in ("practice", "exercises") else "object"
            _field_editor(root, target(name), list(value) if kind == "list" else value, kind=kind, label=name)
    if lesson.equations:
        st.markdown("**Equations**")
        for eq in lesson.equations:
            st.code(eq, language="latex")
    if lesson.labels:
        st.markdown("**On-screen labels:** " + " · ".join(lesson.labels))
    st.markdown("**Sources**")
    if lesson.sources:
        st.dataframe(
            [{"source": s.ref, "exists": s.exists, "problem": s.problem} for s in lesson.sources], hide_index=True
        )
    else:
        st.caption("none recorded")
    _field_editor(root, target("sources"), [s.ref for s in lesson.sources], kind="list", label="sources")
    st.markdown(f"**Prerequisites:** {', '.join(lesson.prerequisites) or 'none'} · **Experiments:** "
                f"{', '.join(lesson.experiments) or 'none'}")  # fmt: skip
    _field_editor(root, target("prerequisites"), list(lesson.prerequisites), kind="list", label="prerequisites")
    _field_editor(root, target("experiments"), list(lesson.experiments), kind="list", label="experiments")
    if lesson.defaulted:
        st.caption(f"Optional fields not set (defaults apply): {', '.join(lesson.defaulted)}")


def tab_narration(root: str, lesson, chapter) -> None:
    from course_kit.studio.inspection import voice

    voice(Path(root), lesson, editing(root))
    rows = []
    audio = {a.cue: a for a in chapter.audio} if chapter else {}
    for cue in lesson.narration:
        a = audio.get(cue.cue)
        rows.append({"cue": cue.cue, "beat": cue.beat, "words": cue.words,
                     "audio": f"{ICONS.get(a.status, '')} {a.status} ({a.evidence})" if a else ""})  # fmt: skip
    st.dataframe(rows, hide_index=True)
    for cue in lesson.narration:
        with st.expander(f"{cue.cue} · {cue.beat}"):
            st.write(cue.text)
            a = audio.get(cue.cue)
            if a and a.path.exists():
                st.audio(str(a.path))
            if a and a.detail:
                st.caption(a.detail)
            if editing(root):
                key = f"cue_{lesson.chapter_id}_{cue.cue}"
                st.text_area("New text", value=cue.text, key=key)
                if st.button("Preview cue change", key=f"{key}_preview"):
                    from course_kit.authoring import ProposalTargetError, preview_cue_text

                    try:
                        ss["studio_proposal"] = (root, preview_cue_text(root, lesson.chapter_id, cue.cue, ss[key]))
                    except ProposalTargetError as exc:
                        ss["studio_message"] = ("error", str(exc))
                    st.rerun()
    if chapter:
        script = chapter.script
        st.markdown(f"**Script** `{script.path.name}`: {ICONS.get(script.status, '')} {script.status}")
        if script.path.exists():
            with st.expander("Readable script"):
                st.markdown(data.read_text(script.path))


def tab_video(root: str, lesson, chapter) -> None:
    if chapter is None:
        st.info("The artifacts of this chapter cannot be computed.")
        return
    from course_kit.studio.inspection import evidence
    from course_kit.studio.story import preview

    preview(Path(root), lesson, editing(root))
    evidence(Path(root), lesson)
    for a in (chapter.video, chapter.timing, chapter.captions):
        st.markdown(f"{ICONS.get(a.status, '')} **{a.kind}** `{a.path.name}`: {a.status} ({a.evidence})"
                    + (f" — {a.detail}" if a.detail else ""))  # fmt: skip
    if chapter.video.path.exists():
        captions = {"Captions": str(chapter.captions.path)} if chapter.captions.path.exists() else None
        with st.container(key=f"studio_video_{lesson.chapter_id}"):
            st.video(str(chapter.video.path), subtitles=captions)
        timing = data.timing(chapter.timing.path)
        if timing:
            inputs = timing.get("inputs", {}).get("files", {}) if isinstance(timing.get("inputs"), dict) else {}
            st.caption(f"quality {timing.get('quality', '?')} · {float(timing.get('duration', 0)):.0f} s · "
                       f"{'narrated' if timing.get('narrated') else 'silent'} · "
                       f"{len(inputs) or 'no'} recorded render input(s)")  # fmt: skip
            with st.expander("Teacher slides"):
                from course_kit.ui.slides import render_slides

                render_slides(data.chapter_spec(root, lesson.part_id, lesson.chapter_id), timing)
    else:
        st.info(f"No video yet. Plan it in the Build panel, or run `course-kit render --part {lesson.part_id} "
                f"--chapter {lesson.chapter_id}`.")  # fmt: skip


def tab_activity(root: str, lesson) -> None:
    activity = data.lesson_json(root, lesson.part_id).get("activities", {}).get(lesson.activity_id, {})
    st.markdown(f"**Activity {lesson.activity_id}: {activity.get('title', '')}**")
    for item in activity.get("try_this", []):
        st.markdown(f"- {item}")
    if activity.get("teacher_notes"):
        st.caption(f"Teacher notes: {activity['teacher_notes']}")
    st.divider()
    st.markdown("**Learner app preview** (the course's own app, started on request)")
    running = learner.status(Path(root))
    if running:
        st.markdown(f"Running at {running['url']} (PID {running['pid']}).")
        st.iframe(running["url"], height=720)
        if editing(root) and st.button("Stop the learner app", key="learner_stop"):
            learner.stop(Path(root))
            st.rerun()
    elif editing(root):
        if st.button("Start the learner app", key="learner_start", icon=":material/play_arrow:"):
            learner.start(Path(root))
            st.rerun()
    else:
        st.caption("Enable editing to start the course's app from Studio, or run "
                   "`uv run streamlit run streamlit_app.py` in the course.")  # fmt: skip


def tab_instructor(root: str, course, lesson) -> None:
    from course_kit.authoring import FieldTarget

    part = next((p for p in course.parts if p.part_id == lesson.part_id), None)
    if part is None or part.error:
        st.error(part.error if part else "part not found")
        return
    st.markdown(f"**{part.part_id}: {part.title}** ({_strategy_label(part.strategy)})")
    st.markdown("**Teaching sequence:** " + " → ".join(part.teaching_sequence))
    st.markdown("**Learning outcomes**")
    for outcome in part.learning_outcomes:
        st.markdown(f"- {outcome}")
    for field, kind in (("title", "str"), ("learning_outcomes", "list"), ("teaching_sequence", "list"),
                        ("strategy", "str")):  # fmt: skip
        _field_editor(root, FieldTarget("part", field, part_id=part.part_id), getattr(part, field), kind=kind,
                      label=f"part {field.replace('_', ' ')}")  # fmt: skip
    if editing(root):
        st.caption("Switching the strategy is blocked until every chapter has the fields it needs: add them in the "
                   "Content tab, or use the Assistant's “Convert this part to a strategy”.")  # fmt: skip
    from course_kit.content_schema import strategy as get_strategy

    needed = get_strategy(part.strategy).part_fields
    for field in ("driving_problem", "project"):
        value = getattr(part, field)
        if not value and field not in needed:
            continue
        with st.expander(field.replace("_", " ").capitalize() + (" — missing" if not value else "")):
            if value:
                st.json(value, expanded=True)
            _field_editor(root, FieldTarget("part", field, part_id=part.part_id), value, kind="object",
                          label=f"part {field.replace('_', ' ')}")  # fmt: skip
    if part.glossary:
        with st.expander("Glossary"):
            for term, meaning in part.glossary.items():
                st.markdown(f"**{term}**: {meaning}")
    if part.knowledge_check:
        with st.expander("Knowledge check"):
            for q in part.knowledge_check.get("questions", []):
                _question(q)
            st.caption(part.knowledge_check.get("closing_prompt", ""))
    if part.next_preview:
        st.caption(f"Next: {part.next_preview}")
    st.divider()
    st.markdown(f"**Course settings**: title *{course.title}*, page title *{course.page_title}*")
    st.caption(course.attribution or "no attribution")
    for field in ("title", "page_title", "attribution"):
        _field_editor(root, FieldTarget("course", field), getattr(course, field), kind="str",
                      label=f"course {field.replace('_', ' ')}")  # fmt: skip


def tab_source(root: str, lesson, chapter) -> None:
    st.markdown(f"**Scene** `{lesson.scene_class}` in `animations/{lesson.part_id}.py` (read, never imported)")
    st.code(data.scene_source(root, lesson.part_id, lesson.scene_class), language="python")
    timing = data.timing(chapter.timing.path) if chapter else None
    inputs = (timing or {}).get("inputs")
    if isinstance(inputs, dict):
        st.markdown("**Render inputs recorded at the last render**")
        st.dataframe([{"file": f, "sha256": h[:16]} for f, h in inputs.get("files", {}).items()], hide_index=True)
    for s in lesson.sources:
        if s.exists and s.path and s.path.suffix.lower() in (".md", ".txt"):
            with st.expander(f"Source `{s.ref}`"):
                st.markdown(data.read_text(s.path, 6000))


def tab_validation(root: str, fp: str, lesson, chapter) -> None:
    report = data.validation(root, fp)
    mine = [d for d in report.diagnostics if d.chapter_id == lesson.chapter_id]
    general = [d for d in report.diagnostics if not d.chapter_id]
    if not report.diagnostics:
        st.success("content OK (course-kit validate reports no problem)")
    for d in mine:
        st.error(f"{d.message}" + (f"  \n`{d.file}` · `{d.field}`" if d.field else ""))
    if general:
        with st.expander(f"{len(general)} course-level problem(s)"):
            for d in general:
                st.warning(d.message)
    others = len(report.diagnostics) - len(mine) - len(general)
    if others:
        st.caption(f"{others} problem(s) in other chapters")
    if chapter:
        st.markdown("**Generated files**")
        st.dataframe(
            [{"kind": a.kind, "cue": a.cue, "file": a.path.name, "status": a.status, "evidence": a.evidence,
              "detail": a.detail} for a in chapter.items],
            hide_index=True,
        )  # fmt: skip


def workspace(root: str, chapter_id: str) -> None:
    fp = data.fingerprint(Path(root))
    lesson = data.lesson(root, fp, chapter_id)
    course = data.course(root, fp)
    chapter = data.chapter_artifacts(root, fp).get(chapter_id)
    st.subheader(f"{lesson.chapter_id} · {lesson.title}")
    st.caption(f"{lesson.part_id} · scene `{lesson.scene_class}` · activity `{lesson.activity_id}` · "
               f"{lesson.cues} cues · {lesson.words} words · target {lesson.target_duration_s:.0f} s")  # fmt: skip
    _show_proposal(root)
    tabs = st.tabs(["Content", "Narration", "Video", "Activity", "Instructor", "Source", "Validation"])
    with tabs[0]:
        tab_content(root, lesson)
    with tabs[1]:
        tab_narration(root, lesson, chapter)
    with tabs[2]:
        tab_video(root, lesson, chapter)
    with tabs[3]:
        tab_activity(root, lesson)
    with tabs[4]:
        tab_instructor(root, course, lesson)
    with tabs[5]:
        tab_source(root, lesson, chapter)
    with tabs[6]:
        tab_validation(root, fp, lesson, chapter)


# --------------------------------------------------------------------------- jobs, assistant, build


def _approval_card(root: str, plan, key: str) -> bool:
    from course_kit.orchestration import APPROVALS

    with st.container(border=True):
        st.markdown(f"**{plan.title}** · {len(plan.steps)} step(s)")
        for s in plan.steps[:30]:
            st.caption(f"{s.title or s.tool} {json.dumps(s.arguments, ensure_ascii=False)[:200]}")
        if plan.approvals:
            st.markdown("Approving allows it to:")
            for a in plan.approvals:
                st.markdown(f"- **{a}**: {APPROVALS[a]}")
        cols = st.columns(2)
        start = cols[0].button(f"Approve {plan.digest[:12]} and start", key=f"{key}_start", type="primary",
                               disabled=not editing(root))  # fmt: skip
        if cols[1].button("Cancel", key=f"{key}_drop"):
            ss.pop(key, None)
            st.rerun()
    return start


def _submit(root: str, plan, key: str) -> None:
    from course_kit.orchestration import ApprovalError, JobError, submit_job

    try:
        job = submit_job(root, plan, approve=plan.digest)
    except (ApprovalError, JobError) as exc:
        ss["studio_message"] = ("error", str(exc))
    else:
        ss["studio_job"] = job.job_id
        if key == "as_plan":
            ss["as_last_job"] = job.job_id
        ss["studio_message"] = ("success", f"Job {job.job_id} started. Its progress shows above the panels; "
                                "its result appears here and in the Jobs tab when it finishes.")  # fmt: skip
    ss.pop(key, None)
    st.rerun()


def _factory_config(root: str) -> dict:
    """The agent settings the factory remembered for this course (``build/factory/state.json``; read only)."""
    path = Path(root) / "build" / "factory" / "state.json"
    try:
        config = json.loads(path.read_text(encoding="utf-8")).get("config", {})
    except (OSError, ValueError, AttributeError):
        return {}
    return config if isinstance(config, dict) else {}


def _agent_fields(root: str) -> dict:
    """Agent backend, model and command for an AI request (empty fields: the agent's defaults)."""
    from course_kit.factory.agent import AGENTS

    config = _factory_config(root)
    stored = config.get("agent") if config.get("agent") in AGENTS else "copilot"
    with st.expander("Agent and model", icon=":material/smart_toy:"):
        agent = st.selectbox(
            "Agent",
            AGENTS,
            index=AGENTS.index(stored),
            key=f"as_agent_{_slug(root)}",
            format_func={"copilot": "GitHub Copilot CLI", "command": "Another agent program (command)"}.get,
        )
        model = st.text_input(
            "Model",
            value=config.get("model") or "",
            key=f"as_model_{_slug(root)}",
            help="Empty: the agent's default (for Copilot, the CLI's or your organization's choice).",
        )
        command = ""
        if agent == "command":
            command = st.text_input(
                "Agent command",
                value=config.get("agent_command") or "",
                key=f"as_command_{_slug(root)}",
                placeholder="aider --yes-always --model {model} --message-file {prompt}",
                help="Run without a shell in the course's working copy. Placeholders: {prompt} {prompt_rel} "
                "{task} {course} {model} {log}.",
            )
    fields: dict = {}
    if agent != "copilot":
        fields["agent"] = agent
    if model.strip():
        fields["model"] = model.strip()
    if command.strip():
        fields["agent_command"] = command.strip()
    return fields


def panel_assistant(root: str, chapter_id: str) -> None:
    from course_kit.orchestration import PlanError, plan_operation

    if not editing(root):
        st.info("AI requests change the course or send it to an agent service: enable editing to use them.")
    op = st.selectbox("Request", list(OPERATIONS), format_func=OPERATIONS.get, key="as_op")
    arguments: dict = {}
    if op == "agent_revision":
        arguments = {"chapter_id": chapter_id, "request": st.text_area("What should change?", key="as_request")}
    elif op == "agent_cue_rewrite":
        fp = data.fingerprint(Path(root))
        cues = [c.cue for c in data.lesson(root, fp, chapter_id).narration]
        arguments = {"chapter_id": chapter_id, "cue": st.selectbox("Cue", cues, key="as_cue"),
                     "instruction": st.text_area("Instruction", key="as_request")}  # fmt: skip
    elif op == "agent_explain":
        whole = st.checkbox("The whole course", key="as_whole")
        arguments = {} if whole else {"chapter_id": chapter_id}
    elif op == "agent_strategy":
        from course_kit.content_schema import STRATEGIES

        lesson = data.lesson(root, data.fingerprint(Path(root)), chapter_id)
        others = [s for s in STRATEGIES if s != lesson.strategy]
        st.caption(f"Part {lesson.part_id} uses {_strategy_label(lesson.strategy)}. The agent adds the fields the "
                   "new strategy needs to every chapter; you review the change set before it is applied.")  # fmt: skip
        arguments = {"part_id": lesson.part_id,
                     "strategy": st.selectbox("New strategy", others, format_func=_strategy_label, key="as_strategy"),
                     "request": st.text_area("Notes for the agent (optional)", key="as_request")}  # fmt: skip
    else:
        arguments = {"media": st.checkbox("Narrate and render the chapter", value=False, key="as_media")}
    arguments |= _agent_fields(root)
    if st.button("Prepare", key="as_prepare", disabled=not editing(root)):
        try:
            ss["as_plan"] = plan_operation(root, op, arguments)
        except PlanError as exc:
            ss["studio_message"] = ("error", str(exc))
        st.rerun()
    if ss.get("as_plan") is not None and str(ss["as_plan"].root) == root:
        if _approval_card(root, ss["as_plan"], "as_plan"):
            _submit(root, ss["as_plan"], "as_plan")
    job = _assistant_result(root)
    if job is not None:
        st.divider()
        st.markdown(f"**Result of the last request** · `{job.job_id}` · {job.status}")
        for s in job.steps:
            if s.message:
                st.caption(s.message)
        if job.error:
            st.error(job.error)
        _review(root, job, where="as")


def _assistant_result(root: str):
    """The newest finished assistant job whose result still needs the author: an undecided change set,
    or the job just submitted from this panel (explanations and cue texts have no decision)."""
    from course_kit.orchestration import assistant, list_jobs

    for job in list_jobs(root):
        if job.active or not job.steps or not job.steps[0].step_id.split("-", 1)[-1].startswith("agent_"):
            continue
        if job.job_id == ss.get("as_last_job"):
            return job
        if assistant.job_changeset(root, job.job_id) is not None and not assistant.review_decision(root, job.job_id):
            return job
    return None


def panel_build(root: str, chapter_id: str, part_id: str) -> None:
    from course_kit.orchestration import PlanError, plan_tools

    scope = st.radio("Scope", ["chapter", "part", "course"], horizontal=True, key="b_scope")
    quality = st.selectbox("Quality", ["recorded", "draft", "final"], key="b_quality")
    unverified = st.checkbox("Also re-render videos of unknown freshness", key="b_unverified")
    fp = data.fingerprint(Path(root))
    plan = data.build_plan(
        root, fp, (part_id,) if scope == "part" else (), (chapter_id,) if scope == "chapter" else (),
        None if quality == "recorded" else quality, unverified,
    )  # fmt: skip
    if plan.up_to_date:
        st.success("Everything in scope is up to date.")
    renders = [c for c in plan.chapters if "render_chapters" in c.actions]
    if renders:
        estimates = []
        for c in renders:
            stats = data.timing(c.artifacts.timing.path) if c.artifacts.timing.path.exists() else {}
            if stats and stats.get("quality") == c.quality and stats.get("scene_seconds"):
                estimates.append(stats["scene_seconds"])
        st.caption(
            f"{len(renders)} renders. Prior scene time for {len(estimates)} at matching quality "
            f"was {sum(estimates):.1f} s, excluding packaging."
        )
    for line in plan.lines():
        st.caption(line)
    if plan.actions and st.button("Prepare build job", key="b_prepare", disabled=not editing(root)):
        try:
            ss["b_plan"] = plan_tools(root, plan.to_calls(), title=f"media update ({scope})")
        except PlanError as exc:
            ss["studio_message"] = ("error", str(exc))
        st.rerun()
    if ss.get("b_plan") is not None and str(ss["b_plan"].root) == root:
        if _approval_card(root, ss["b_plan"], "b_plan"):
            _submit(root, ss["b_plan"], "b_plan")


def _review(root: str, job, where: str = "jobs") -> None:
    """The result of a finished assistant job: change set, cue text or explanation.

    ``where`` prefixes the widget keys, so the same review can be shown in the Assistant and Jobs panels.
    """
    from course_kit.orchestration import assistant

    step = job.steps[0] if job.steps else None
    result = step.result if step else {}
    if result.get("explanation"):
        st.markdown(result["explanation"])
    if result.get("text") is not None and step.step_id.endswith("agent_cue_rewrite"):
        st.markdown(f"**Proposed text for {result['cue']}:** {result['text']}")
        for note in result.get("notes", []):
            st.caption(note)
        if st.button("Review as a cue proposal", key=f"{where}_rv_cue_{job.job_id}", disabled=not editing(root)):
            from course_kit.authoring import preview_cue_text

            ss["studio_proposal"] = (root, preview_cue_text(root, result["chapter_id"], result["cue"], result["text"]))
            st.rerun()
    cs = assistant.job_changeset(root, job.job_id)
    if cs is None:
        return
    decision = assistant.review_decision(root, job.job_id)
    st.markdown(f"**Change set** ({len(cs.files)} file(s)){f' · {decision}' if decision else ''}")
    if cs.summary:
        st.caption(cs.summary[-1500:])
    for problem in cs.problems():
        st.error(problem)
    if cs.resolved:
        st.success(f"Resolves {len(cs.resolved)} validation problem(s).")
    for f in cs.files:
        with st.expander(f"{f.op}: {f.path}"):
            st.code(f.diff, language="diff")
    if decision:
        return
    if not editing(root):
        st.caption("Enable editing in the sidebar to apply or discard these changes.")
    cols = st.columns(2)
    if cols[0].button(f"Apply {cs.digest[:12]}", key=f"{where}_rv_apply_{job.job_id}", type="primary",
                      disabled=not (cs.approvable and editing(root))):  # fmt: skip
        try:
            applied = assistant.apply_job_changes(root, job.job_id, approve=cs.digest)
            ss["studio_message"] = ("success", f"Applied {len(cs.files)} file(s)"
                                    + ("" if applied.verified else f" (not verified: {applied.problems})"))  # fmt: skip
        except Exception as exc:  # shown to the author; nothing was written unless the message says so
            ss["studio_message"] = ("error", f"{type(exc).__name__}: {exc}")
        data.refresh()
        st.rerun()
    if cols[1].button("Discard", key=f"{where}_rv_discard_{job.job_id}", disabled=not editing(root)):
        assistant.discard_job_changes(root, job.job_id)
        st.rerun()


def _job_view(root: str, job) -> None:
    from course_kit.orchestration import read_log

    st.markdown(f"**{job.title}** · `{job.job_id}` · {job.status}")
    for s in job.steps:
        code = "" if s.exit_code is None else f" (exit {s.exit_code})"
        st.caption(f"{s.status}{code} · {s.step_id}{f' — {s.message}' if s.message else ''}")
    if job.error:
        st.error(job.error)
    ran = [s.step_id for s in job.steps if s.status != "pending"]
    if ran:
        step = st.selectbox("Log", ran, index=len(ran) - 1, key=f"j_log_{job.job_id}")
        st.code(read_log(root, job.job_id, step)[0][-12000:] or "(empty)", language="text")
    if not job.active:
        _review(root, job)


def panel_jobs(root: str) -> None:
    from course_kit.orchestration import cancel_job, job_plan, list_jobs, resume_job
    from course_kit.orchestration.model import RESUMABLE

    jobs = list_jobs(root)
    if not jobs:
        st.caption("No jobs yet. Jobs start from the Assistant and Build panels after approval.")
        return
    ids = [j.job_id for j in jobs]
    if ss.get("studio_job") not in ids:
        ss["studio_job"] = ids[0]
    labels = {j.job_id: f"{j.job_id} · {j.status} · {j.title}" for j in jobs}
    st.selectbox("Job", ids, key="studio_job", format_func=labels.get)
    job = next(j for j in jobs if j.job_id == ss["studio_job"])
    if job.active:
        if st.button("Cancel job", key="j_cancel", disabled=not editing(root)):
            cancel_job(root, job.job_id)
            st.rerun()
    elif job.status in RESUMABLE:
        digest = job_plan(root, job.job_id).digest
        if st.button(f"Resume (approve {digest[:12]})", key="j_resume", disabled=not editing(root)):
            try:
                resume_job(root, job.job_id, approve=digest)
            except Exception as exc:  # stale content or a busy course: shown to the author
                ss["studio_message"] = ("error", str(exc))
            st.rerun()
    _job_view(root, job)


def _finished_message(root: str, job_id: str) -> tuple[str, str]:
    """What a job that just finished did, and where to look at its result."""
    from course_kit.orchestration import job_status

    try:
        job = job_status(root, job_id)
    except Exception as exc:  # a removed job folder: say so instead of failing the page
        return "warning", f"Job {job_id} finished, but its status cannot be read: {exc}"
    detail = "; ".join(s.message for s in job.steps if s.message) or job.error
    where = (
        "Review and apply the changes under “Result of the last request” in the Assistant tab (or in Jobs)."
        if any(s.step_id.split("-", 1)[-1].startswith("agent_") for s in job.steps)
        else "Details and logs are in the Jobs tab."
    )
    kind = "success" if job.status == "succeeded" else "error"
    return kind, f"Job {job_id} {job.status}" + (f": {detail}" if detail else "") + f". {where}"


@st.fragment(run_every=2.0)
def _monitor(root: str) -> None:
    """While a job runs, refresh its status every 2 s; rerun the app when it finishes."""
    from course_kit.orchestration import active_job

    job = active_job(root)
    if job is None:
        watched = ss.pop("studio_watching", None)
        if watched:
            ss["studio_message"] = _finished_message(root, watched)
            data.refresh()
            st.rerun(scope="app")
        return
    ss["studio_watching"] = job.job_id
    done = sum(s.status == "succeeded" for s in job.steps)
    st.info(f"Job {job.job_id} {job.status}: {done}/{len(job.steps)} step(s) · {job.title}", icon=":material/sync:")


def right_panel(root: str, chapter_id: str, part_id: str) -> None:
    _monitor(root)
    tabs = st.tabs(["Assistant", "Build", "Jobs", "Publish"])
    with tabs[0]:
        panel_assistant(root, chapter_id)
    with tabs[1]:
        panel_build(root, chapter_id, part_id)
    with tabs[2]:
        panel_jobs(root)
    with tabs[3]:
        from course_kit.studio.publish import panel

        panel(Path(root), editing(root))


# --------------------------------------------------------------------------- page


def main() -> None:
    st.set_page_config(page_title="Course Studio", page_icon=":material/edit_note:", layout="wide")
    if created := ss.pop("studio_created_course", None):
        from course_kit.studio.start import open_created

        open_created(created)
    root, chapter_id = explorer()
    message = ss.pop("studio_message", None)
    if message:
        getattr(st, message[0])(message[1])
    if not root or not chapter_id:
        return
    fp = data.fingerprint(Path(root))
    part_id = data.lesson(root, fp, chapter_id).part_id
    if st.sidebar.toggle("Guided workspace", key="studio_guided"):
        guided(root, chapter_id, part_id)
        return
    center, right = st.columns([0.66, 0.34], gap="large")
    with center:
        workspace(root, chapter_id)
    with right:
        right_panel(root, chapter_id, part_id)


def guided(root: str, chapter_id: str, part_id: str) -> None:
    """One task at a time, using the same approvals and services as the full workspace."""
    from course_kit.studio.publish import panel

    fp = data.fingerprint(Path(root))
    lesson = data.lesson(root, fp, chapter_id)
    chapter = data.chapter_artifacts(root, fp).get(chapter_id)
    st.subheader(lesson.title)
    _monitor(root)
    _show_proposal(root)
    task = st.radio(
        "What would you like to do?",
        ["Lesson", "Narration", "Activity", "Ask AI", "Build", "Preview", "Jobs", "Share"],
        horizontal=True,
        key="guided_task",
    )
    if task == "Lesson":
        tab_content(root, lesson)
    elif task == "Narration":
        tab_narration(root, lesson, chapter)
    elif task == "Activity":
        tab_activity(root, lesson)
    elif task == "Ask AI":
        st.caption("Describe one change, then review the proposed work before it runs.")
        panel_assistant(root, chapter_id)
    elif task == "Build":
        panel_build(root, chapter_id, part_id)
    elif task == "Preview":
        tab_video(root, lesson, chapter)
    elif task == "Jobs":
        panel_jobs(root)
    else:
        panel(Path(root), editing(root))
