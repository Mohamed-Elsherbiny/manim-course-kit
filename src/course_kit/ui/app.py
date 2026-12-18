"""Course pages: sidebar navigation, part overview, chapter pages, knowledge checks and instructor guide.

A course's ``streamlit_app.py`` calls :func:`run` with a function that renders one activity by
its id; everything else (titles, parts, attribution) comes from ``content/course.json`` and
``content/<part>/lesson.json``. A part's pedagogical ``strategy`` decides the steps of its chapter
pages (:mod:`course_kit.ui.steps`), adds a project page (project-based learning) and locks later
chapters until the current one is mastered (mastery learning; teacher mode opens every page).
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from pathlib import Path

import streamlit as st

from course_kit.content_schema import DEFAULT_STRATEGY
from course_kit.content_schema import strategy as get_strategy
from course_kit.registry import ChapterSpec, PartSpec, available_parts, load_course, load_part

from . import state, steps
from .extensions import AppHooks, _hooks, _lab
from .i18n import t
from .learning import find_passage, interactive
from .slides import render_slides

ss = st.session_state
OVERVIEW = "overview"
CHECK = "check"
INSTRUCTOR = "instructor"
PROJECT = "project"
ROLES = ("learner", "teacher")
STEP_ICONS = (
    ":material/psychology_alt:",
    ":material/smart_display:",
    ":material/science:",
    ":material/rate_review:",
)
RUBRIC_LEVELS = ("not_yet", "partly", "fully")
_LABS: dict[str, Callable[[str], None]] = {}


def nav_key(part_id: str) -> str:
    return f"nav_page_{part_id}"


def _go(part_id: str, page: str) -> None:
    ss[nav_key(part_id)] = page


@st.cache_data(show_spinner=False)
def _read_timing(path: str, mtime: float) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def media_timing(ch: ChapterSpec) -> dict | None:
    """Measured timing of the packaged video (duration, narration sources), if it exists."""
    if not (ch.video_path.exists() and ch.timing_path.exists()):
        return None
    try:
        return _read_timing(str(ch.timing_path), ch.timing_path.stat().st_mtime)
    except (OSError, ValueError):
        return None


def video_seconds(ch: ChapterSpec) -> float:
    timing = media_timing(ch)
    return float(timing["duration"]) if timing else ch.target_duration_s


def _reset_all() -> None:
    for key in list(ss.keys()):
        del ss[key]
    st.cache_data.clear()


def _reset_chapter(ch: ChapterSpec) -> None:
    state.clear_prefix(ch.activity_id.lower() + "_")
    state.clear_prefix(f"pred_{ch.id}")
    state.clear_prefix(f"refl_{ch.id}")
    state.clear_prefix(f"step_{ch.id}_")
    ss.pop(steps.mastered_key(ch), None)
    ss[steps.code_generation_key(ch)] = ss.get(steps.code_generation_key(ch), 0) + 1


def has_project(part: PartSpec) -> bool:
    return get_strategy(part.strategy).id == "project_based" and bool(part.project)


def _after_chapters(part: PartSpec) -> str:
    return PROJECT if has_project(part) else CHECK


def _gated(part: PartSpec) -> bool:
    """Mastery learning locks later pages for learners (teacher mode opens every page)."""
    return get_strategy(part.strategy).gated and not state.teacher_mode()


def _locked_by(part: PartSpec, page: str) -> ChapterSpec | None:
    """The first chapter to master before ``page`` opens, or None when it is open."""
    if not _gated(part):
        return None
    ids = part.chapter_ids()
    if page in ids:
        before = part.chapters[: ids.index(page)]
    elif page in (CHECK, PROJECT):
        before = part.chapters
    else:
        return None
    return next((ch for ch in before if not ss.get(steps.mastered_key(ch))), None)


def _locked_page(part: PartSpec, blocker: ChapterSpec, message: str) -> None:
    n = _number(part, blocker.id)
    st.warning(message, icon=":material/lock:")
    st.button(t("go_to_chapter", n=n), on_click=_go, args=(part.part_id, blocker.id), key="locked_go",
              type="primary", icon=":material/arrow_forward:")  # fmt: skip


def _done(part: PartSpec, page: str) -> bool:
    if page == CHECK:
        return bool(ss.get(f"kc_{part.part_id}_submitted"))
    if page in (OVERVIEW, INSTRUCTOR, PROJECT):
        return False
    return bool(ss.get(part.chapter(page).completion_key))


def _mark(part: PartSpec, ch: ChapterSpec) -> str:
    if _done(part, ch.id):
        return ":green[:material/check_circle:]"
    if _locked_by(part, ch.id):
        return ":gray[:material/lock:]"
    return ":gray[:material/radio_button_unchecked:]"


def _number(part: PartSpec, chapter_id: str) -> int:
    return part.chapter_ids().index(chapter_id) + 1


def _next_open(part: PartSpec) -> str:
    for ch in part.chapters:
        if not ss.get(ch.completion_key):
            return ch.id
    return _after_chapters(part)


def sidebar() -> tuple[PartSpec, str]:
    sb = st.sidebar
    if os.getenv("COURSE_SHOW_REVISION") == "1":
        from course_kit.deploy_cli import _git

        try:
            revision = _git(load_course().root, "rev-parse", "HEAD")
        except OSError:
            revision = ""
        if revision:
            sb.caption(f"Revision {revision}")
    parts = available_parts()
    sb.markdown(f"### :material/school: {load_course().title}")
    state.init("nav_part", next(iter(parts)))
    if ss["nav_part"] not in parts:
        ss["nav_part"] = next(iter(parts))
    sb.selectbox(t("course_part"), list(parts), format_func=parts.get, key="nav_part")
    state.init("course_role", "learner")
    sb.radio(t("role_label"), ROLES, format_func=lambda r: t(f"role_{r}"), key="course_role", horizontal=True)
    teacher = state.teacher_mode()
    part = load_part(ss["nav_part"])
    extra = [PROJECT] if has_project(part) else []
    pages = [OVERVIEW, *part.chapter_ids(), *extra, CHECK] + ([INSTRUCTOR] if teacher else [])
    titles = {OVERVIEW: t("page_overview"), CHECK: t("page_check"), INSTRUCTOR: t("page_instructor"),
              PROJECT: t("page_project")}  # fmt: skip
    titles.update({c.id: f"{i}. {c.title}" for i, c in enumerate(part.chapters, start=1)})
    key = nav_key(part.part_id)
    state.init(key, OVERVIEW)
    if ss[key] not in pages:
        ss[key] = OVERVIEW
    sb.radio(t("chapter_label"), pages, format_func=titles.get, key=key, label_visibility="collapsed")
    n_done = sum(bool(ss.get(c.completion_key)) for c in part.chapters)
    sb.progress(n_done / len(part.chapters), text=t("progress_text", done=n_done, total=len(part.chapters)))
    marks = " ".join(_mark(part, c) + f"{i}" for i, c in enumerate(part.chapters, start=1))
    sb.markdown(marks)
    sb.caption(t("completion_note"))
    page = ss[key]
    with sb.expander(t("session"), icon=":material/settings:"):
        if page not in (OVERVIEW, CHECK, INSTRUCTOR, PROJECT):
            st.button(
                t("reset_chapter"),
                on_click=_reset_chapter,
                args=(part.chapter(page),),
                key="reset_chapter",
                icon=":material/restart_alt:",
            )
        st.download_button(
            t("download_progress"),
            progress_markdown(part),
            file_name=f"{part.part_id}_progress.md",
            mime="text/markdown",
            key="progress_dl_sidebar",
            on_click="ignore",
            icon=":material/download:",
        )
        st.button(t("reset_all"), on_click=_reset_all, key="reset_all", icon=":material/delete_sweep:")
    if teacher:
        sb.caption(t("teacher_mode_note"))
    sb.caption(t("media", edition=part.media_edition))
    return part, page


def _scroll_to_top_on_change(page_id: str) -> None:
    # The slot exists on every run, so the elements below keep their positions and embedded
    # components (the code runner) are not remounted by the first rerun after a page change.
    slot = st.empty()
    if ss.get("_last_page") != page_id:
        ss["_last_page"] = page_id
        slot.html(
            "<script>{ const m = window.parent.document.querySelector('[data-testid=\"stMain\"]');"
            "if (m) { m.scrollTo({top: 0}); } window.scrollTo(0, 0); }</script>",
            unsafe_allow_javascript=True,
        )


# ---------------------------------------------------------------------------
# overview
# ---------------------------------------------------------------------------


def overview(part: PartSpec) -> None:
    st.title(part.short_title)
    st.subheader(part.title.split("—", 1)[-1].strip())
    minutes = sum(video_seconds(ch) for ch in part.chapters) / 60
    st.caption(
        t("overview_stats", chapters=len(part.chapters), minutes=f"{minutes:.0f}", activities=len(part.activities))
    )
    if load_course().attribution:
        st.caption(load_course().attribution)
    strategy = get_strategy(part.strategy)
    if strategy.id != DEFAULT_STRATEGY:
        st.caption(t("strategy_caption", name=t(f"strategy_{strategy.id}")))
    st.markdown(" → ".join(f"**{s}**" for s in part.teaching_sequence))
    if part.driving_problem:
        with st.container(border=True):
            st.subheader(f":material/extension: {t('driving_problem')}")
            st.markdown(part.driving_problem["scenario"])
            st.markdown(t("driving_question", text=part.driving_problem["question"]))
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader(t("learn_to"))
        st.markdown("\n".join(f"- {o}" for o in part.learning_outcomes))
    with right, st.container(border=True):
        st.subheader(t("how_works"))
        for step in strategy.steps:
            if not step.optional:
                st.markdown(f"{steps.ICONS[steps.label(step)]} {steps.how(step)}")
        nxt = _next_open(part)
        labels = {CHECK: t("go_check"), PROJECT: t("go_project")}
        label = (
            t("start_first")
            if nxt == part.chapter_ids()[0] and not ss.get(part.chapters[0].completion_key)
            else labels.get(nxt) or t("continue_chapter", n=_number(part, nxt))
        )
        st.button(
            label,
            on_click=_go,
            args=(part.part_id, nxt),
            key="overview_start",
            type="primary",
            icon=":material/arrow_forward:",
        )
    st.subheader(t("chapters"))
    cols = st.columns(3)
    for i, ch in enumerate(part.chapters):
        act = part.activities[ch.activity_id]
        with cols[i % 3].container(border=True, height=250):
            st.markdown(f"**{i + 1}. {ch.title}**")
            if ss.get(ch.completion_key):
                st.badge(t("completed"), icon=":material/check:", color="green")
            else:
                st.badge(
                    t("minutes_video", minutes=f"{video_seconds(ch) / 60:.1f}"),
                    icon=":material/smart_display:",
                    color="gray",
                )
            st.caption(ch.objective)
            st.caption(f":material/science: {ch.activity_id} · {act['title']}")
            st.button(
                t("open"),
                on_click=_go,
                args=(part.part_id, ch.id),
                key=f"open_{ch.id}",
                icon=":material/open_in_new:",
            )
    if part.glossary:
        with st.expander(t("key_terms", n=len(part.glossary)), icon=":material/menu_book:"):
            st.markdown("\n".join(f"- **{term}** — {text}" for term, text in part.glossary.items()))


# ---------------------------------------------------------------------------
# chapter page
# ---------------------------------------------------------------------------


def _video(ch: ChapterSpec) -> None:
    if ch.video_path.exists():
        subtitles = {t("caption_track"): str(ch.caption_path)} if ch.caption_path.exists() else None
        # A chapter-specific container forces a fresh <video> element, so caption tracks of
        # a previously viewed chapter are never carried over by the browser.
        with st.container(key=f"video_{ch.id}"):
            if not interactive(ch, media_timing(ch) or {}):
                st.video(str(ch.video_path), subtitles=subtitles)
        timing = media_timing(ch) or {}
        sources = timing.get("audio_sources", [])
        if not timing.get("narrated"):
            voice = t("silent_edition")
        elif any(s.startswith("kokoro:") for s in sources):
            voice = t("narrated_synthesized")
        else:
            voice = t("narrated_instructor")
        st.caption(t("video_caption", voice=voice))
    else:
        _missing_video(ch)


def _missing_video(ch: ChapterSpec) -> None:
    rel = ch.video_path.relative_to(ch.video_path.parents[3])
    st.info(
        t(
            "missing_video",
            chapter=ch.id,
            path=rel,
            command=f"uv run course-kit render --part {ch.part_id} --chapter {ch.id}",
        ),
        icon=":material/videocam_off:",
    )


def _slides(ch: ChapterSpec) -> None:
    """Teacher edition: the chapter animation as silent slides that the teacher narrates live."""
    timing = media_timing(ch)
    if timing is None:
        _missing_video(ch)
        with st.expander(t("transcript"), icon=":material/notes:"):
            st.markdown("\n\n".join(cue.text for cue in ch.narration))
        return
    render_slides(ch, timing)
    st.caption(t("slides_caption"))


_choice_question = steps.choice_question


def _nav_buttons(part: PartSpec, ch: ChapterSpec, suffix: str) -> None:
    ids = part.chapter_ids()
    i = ids.index(ch.id)
    prev_page = ids[i - 1] if i > 0 else OVERVIEW
    nxt = ids[i + 1] if i + 1 < len(ids) else _after_chapters(part)
    prev_label = t("page_overview") if prev_page == OVERVIEW else f"{i}. {part.chapter(prev_page).title}"
    nxt_label = {CHECK: t("page_check"), PROJECT: t("page_project")}.get(nxt) or f"{i + 2}. {part.chapter(nxt).title}"
    c1, c2 = st.columns(2)
    c1.button(
        prev_label,
        on_click=_go,
        args=(part.part_id, prev_page),
        key=f"nav_prev{suffix}",
        icon=":material/arrow_back:",
    )
    with c2:
        st.button(
            nxt_label,
            on_click=_go,
            args=(part.part_id, nxt),
            key=f"nav_next{suffix}",
            type="primary",
            icon=":material/arrow_forward:",
            width="stretch",
            disabled=_gated(part) and not ss.get(steps.mastered_key(ch)),
        )


def _step_predict(part: PartSpec, ch: ChapterSpec, step, title: str) -> None:
    with st.container(border=True):
        st.subheader(title)
        _choice_question(f"pred_{ch.id}", ch.prediction, graded=False, button=t("lock_prediction"))


def _step_watch(part: PartSpec, ch: ChapterSpec, step, title: str) -> None:
    st.subheader(title)
    if state.teacher_mode():
        with st.container(key=f"slides_{ch.id}"):
            _slides(ch)
        if ch.equations:
            with st.expander(t("key_equations"), icon=":material/function:"):
                for eq in ch.equations:
                    st.latex(eq)
        return
    left, right = st.columns([3, 2], gap="medium")
    with left:
        _video(ch)
    with right:
        tabs = st.tabs([t("transcript"), t("key_equations")] if ch.equations else [t("transcript")])
        with tabs[0], st.container(height=360):
            find_passage(ch, media_timing(ch) or {})
            for cue in ch.narration:
                st.markdown(cue.text)
        if ch.equations:
            with tabs[1], st.container(height=360):
                for eq in ch.equations:
                    st.latex(eq)


def _step_explore(part: PartSpec, ch: ChapterSpec, step, title: str) -> None:
    act = part.activities[ch.activity_id]
    st.subheader(title)
    if act.get("try_this"):
        with st.expander(t("try_this"), icon=":material/tips_and_updates:"):
            st.markdown("\n".join(f"{i}. {item}" for i, item in enumerate(act["try_this"], start=1)))
    if state.teacher_mode() and act.get("teacher_notes"):
        st.caption(":material/co_present: " + t("teacher_note", text=act["teacher_notes"]))
    with st.container(border=True):
        # Older course wrappers register their renderer directly in _LABS.
        render = _lab.get() or _LABS["render"]
        render(ch.activity_id)
    if step.label == "investigate" and ch.inquiry.get("evidence_prompt"):
        state.init(steps.key(ch, "evidence"), "")
        st.text_area(ch.inquiry["evidence_prompt"], key=steps.key(ch, "evidence"))


def _step_reflect(part: PartSpec, ch: ChapterSpec, step, title: str) -> None:
    with st.container(border=True):
        st.subheader(title)
        _choice_question(f"refl_{ch.id}", ch.reflection, graded=True, button=t("check_answer"))


RENDERERS = {
    "predict": _step_predict,
    "watch": _step_watch,
    "explore": _step_explore,
    "reflect": _step_reflect,
    **steps.RENDERERS,
}


def chapter_page(part: PartSpec, ch: ChapterSpec) -> None:
    n = len(part.chapters)
    idx = _number(part, ch.id)
    st.caption(t("chapter_caption", part=part.short_title, index=idx, total=n, chapter=ch.id))
    st.title(f"{ch.id} · {ch.title}")
    blocker = _locked_by(part, ch.id)
    if blocker:
        _locked_page(part, blocker, t("locked", n=_number(part, blocker.id), title=blocker.title))
        return
    st.progress(idx / n)
    st.info(t("objective", text=ch.objective), icon=":material/flag:")
    if part.driving_problem:
        st.caption(":material/extension: " + t("driving_banner", text=part.driving_problem["question"]))
    strategy = get_strategy(part.strategy)
    if strategy.gated and state.teacher_mode():
        st.caption(":material/lock_open: " + t("mastery_teacher_note"))

    for number, step in enumerate(steps.visible(strategy, ch), start=1):
        RENDERERS[step.renderer](part, ch, step, steps.heading(number, step, part, ch))

    after_chapter = _hooks.get().after_chapter
    if after_chapter:
        after_chapter(part, ch)

    st.divider()
    state.init(ch.completion_key, False)
    waiting = _gated(part) and not ss.get(steps.mastered_key(ch))
    st.checkbox(t("finished_chapter"), key=ch.completion_key, disabled=waiting,
                help=t("locked_complete") if waiting else None)  # fmt: skip
    _nav_buttons(part, ch, "")


# ---------------------------------------------------------------------------
# knowledge check
# ---------------------------------------------------------------------------


def knowledge_check(part: PartSpec) -> None:
    kc = part.knowledge_check
    pid = part.part_id
    st.caption(f"{part.short_title} · {t('page_check')}")
    st.title(t("page_check"))
    blocker = _locked_by(part, CHECK)
    if blocker:
        _locked_page(part, blocker, t("locked_check"))
        return
    st.markdown(t("kc_intro", n=len(kc["questions"])))
    with st.form(f"kc_{pid}_form"):
        for i, q in enumerate(kc["questions"]):
            state.register(f"kc_{pid}_q{i}")
            st.radio(
                f"{i + 1}. {q['question']}",
                range(len(q["options"])),
                format_func=lambda j, q=q: q["options"][j],
                key=f"kc_{pid}_q{i}",
                index=None,
            )
        submitted = st.form_submit_button(t("kc_submit"), type="primary")
    if submitted:
        ss[f"kc_{pid}_submitted"] = True
    if ss.get(f"kc_{pid}_submitted"):
        score = 0
        for i, q in enumerate(kc["questions"]):
            ok = ss.get(f"kc_{pid}_q{i}") == q["correct"]
            score += ok
            verdict = t("kc_correct") if ok else t("kc_suggested", answer=q["options"][q["correct"]])
            (st.success if ok else st.error)(f"{i + 1}. {verdict} — {q['explanation']}")
        st.metric(t("kc_score"), f"{score} / {len(kc['questions'])}")
        st.button(t("kc_retry"), on_click=_retry_kc, args=(pid,), key="kc_retry", icon=":material/replay:")
    st.subheader(t("closing_statement"))
    st.markdown(f"> {kc['closing_prompt']}")
    state.init(f"kc_{pid}_purpose", "")
    state.init(f"kc_{pid}_test", "")
    c1, c2 = st.columns(2)
    c1.text_input(t("first_blank"), key=f"kc_{pid}_purpose")
    c2.text_input(t("second_blank"), key=f"kc_{pid}_test")
    a, b = ss[f"kc_{pid}_purpose"], ss[f"kc_{pid}_test"]
    if a and b:
        filled = kc["closing_prompt"].replace("___", a, 1).replace("___", b, 1)
        st.success(filled)
    if part.driving_problem:
        dp = part.driving_problem
        st.subheader(f":material/extension: {t('driving_answer_title')}")
        response = {"prompt": t("driving_question", text=dp["question"]), "model_answer": dp["model_answer"]}
        steps.written_response(f"kc_{pid}_driving", response)
    if part.next_preview:
        st.caption(part.next_preview)
    c1, c2 = st.columns(2)
    c1.button(
        t("back_overview"),
        on_click=_go,
        args=(pid, OVERVIEW),
        key="kc_back",
        icon=":material/arrow_back:",
    )
    c2.download_button(
        t("download_progress"),
        progress_markdown(part),
        file_name=f"{pid}_progress.md",
        mime="text/markdown",
        key="progress_dl_kc",
        on_click="ignore",
        icon=":material/download:",
    )


def _retry_kc(pid: str) -> None:
    state.clear_prefix(f"kc_{pid}_q")
    ss.pop(f"kc_{pid}_submitted", None)


def progress_markdown(part: PartSpec) -> str:
    """Session-local summary a learner can keep or hand in; nothing is stored server-side."""
    pid = part.part_id
    n_done = sum(bool(ss.get(c.completion_key)) for c in part.chapters)
    lines = [
        f"# {t('pm_title', part=part.short_title)}",
        "",
        t("pm_chapters", done=n_done, total=len(part.chapters)),
        "",
    ]
    strategy = get_strategy(part.strategy)
    for i, ch in enumerate(part.chapters, start=1):
        status = t("pm_complete") if ss.get(ch.completion_key) else t("pm_open")
        lines.append(f"## {i}. {ch.title} ({ch.id}) — {status}")
        for step in steps.visible(strategy, ch):
            lines += ["- " + line for line in _summary_lines(step, ch)]
        lines.append("")
    kc = part.knowledge_check
    if ss.get(f"kc_{pid}_submitted"):
        score = sum(ss.get(f"kc_{pid}_q{i}") == q["correct"] for i, q in enumerate(kc["questions"]))
        lines.append(t("pm_kc", score=score, total=len(kc["questions"])))
    else:
        lines.append(t("pm_kc_none"))
    a, b = ss.get(f"kc_{pid}_purpose"), ss.get(f"kc_{pid}_test")
    if a and b:
        lines += ["", t("pm_closing", text=kc["closing_prompt"].replace("___", a, 1).replace("___", b, 1))]
    if part.driving_problem:
        answer = str(ss.get(f"kc_{pid}_driving", "")).strip() or t("pm_not_answered")
        lines += ["", t("pm_driving", text=answer)]
    if has_project(part):
        lines += ["", *_project_lines(part)]
    return "\n".join(lines) + "\n"


def _summary_lines(step, ch: ChapterSpec) -> list[str]:
    if step.renderer == "predict":
        pred = ss.get(f"pred_{ch.id}")
        return [t("pm_prediction", answer=ch.prediction["options"][pred] if pred is not None else t("pm_not_answered"))]
    if step.renderer == "reflect":
        refl, r = ss.get(f"refl_{ch.id}"), ch.reflection
        if refl is None:
            return [t("pm_reflection_none")]
        verdict = t("pm_correct") if refl == r["correct"] else t("pm_suggested", answer=r["options"][r["correct"]])
        return [t("pm_reflection", answer=r["options"][refl], verdict=verdict)]
    return steps.summary_lines(step, ch)


# ---------------------------------------------------------------------------
# project page (project-based learning)
# ---------------------------------------------------------------------------


def _rubric_key(part: PartSpec, i: int) -> str:
    return f"proj_{part.part_id}_rubric_{i}"


def _project_lines(part: PartSpec) -> list[str]:
    project = part.project
    lines = [f"## {t('pm_project', title=project['title'])}", ""]
    for ch in part.chapters:
        if ch.milestone:
            done, total = steps.milestone_progress(ch)
            lines.append(f"- {ch.id}: {ch.milestone['task']} ({done}/{total})")
    for i, row in enumerate(project["rubric"]):
        level = ss.get(_rubric_key(part, i))
        lines.append("- " + t("pm_rubric", criterion=row["criterion"],
                              level=t(f"rubric_{level}") if level else t("pm_not_answered")))  # fmt: skip
    notes = str(ss.get(f"proj_{part.part_id}_notes", "")).strip()
    return lines + ([t("pm_notes", name=t("project_notes"), text=notes)] if notes else [])


def project_page(part: PartSpec) -> None:
    project, pid = part.project, part.part_id
    st.caption(f"{part.short_title} · {t('page_project')}")
    st.title(f"{t('page_project')}: {project['title']}")
    blocker = _locked_by(part, PROJECT)
    if blocker:
        _locked_page(part, blocker, t("locked_check"))
        return
    st.markdown(project["brief"])
    st.info(t("project_deliverable", text=project["deliverable"]), icon=":material/assignment:")
    st.subheader(t("project_milestones"))
    rows = []
    for i, ch in enumerate(part.chapters, start=1):
        if ch.milestone:
            done, total = steps.milestone_progress(ch)
            rows.append({t("project_col_chapter"): f"{i}. {ch.title}", t("project_col_task"): ch.milestone["task"],
                         t("project_col_done"): f"{done}/{total}"})  # fmt: skip
    if rows:
        st.dataframe(rows, hide_index=True)
    st.subheader(t("project_rubric"))
    for i, row in enumerate(project["rubric"]):
        state.register(_rubric_key(part, i))
        st.radio(f"**{row['criterion']}** — {row['description']}", RUBRIC_LEVELS, key=_rubric_key(part, i),
                 format_func=lambda level: t(f"rubric_{level}"), index=None, horizontal=True)  # fmt: skip
    state.init(f"proj_{pid}_notes", "")
    st.text_area(t("project_notes"), key=f"proj_{pid}_notes")
    c1, c2 = st.columns(2)
    c1.download_button(
        t("project_download"),
        "\n".join(_project_lines(part)) + "\n",
        file_name=f"{pid}_project.md",
        mime="text/markdown",
        key="project_dl",
        on_click="ignore",
        icon=":material/download:",
    )
    c2.button(t("page_check"), on_click=_go, args=(pid, CHECK), key="project_next", type="primary",
              icon=":material/arrow_forward:", width="stretch")  # fmt: skip


# ---------------------------------------------------------------------------
# instructor guide (teacher mode only)
# ---------------------------------------------------------------------------


def instructor_page(part: PartSpec) -> None:
    st.caption(f"{part.short_title} · {t('page_instructor')}")
    st.title(t("page_instructor"))
    st.markdown(
        t(
            "ig_intro",
            chapters=len(part.chapters),
            minutes=f"{part.total_target_s / 60:.0f}",
            activities=len(part.activities),
        )
    )
    st.markdown(t("ig_presenting"))
    st.subheader(t("ig_chapters"))
    strategy = get_strategy(part.strategy)
    for i, ch in enumerate(part.chapters, start=1):
        act = part.activities[ch.activity_id]
        with st.expander(f"{i}. {ch.title} ({ch.id}) · ~{ch.target_duration_s / 60:.1f} min · {ch.activity_id}"):
            st.markdown(t("ig_objective", text=ch.objective))
            for step in steps.visible(strategy, ch):
                for line in _guide_lines(step, ch):
                    st.markdown(line)
            st.markdown(
                t("ig_activity", activity=ch.activity_id, title=act["title"], notes=act.get("teacher_notes", ""))
            )
            if act.get("try_this"):
                st.markdown(t("ig_prompts", prompts=" · ".join(act["try_this"])))
    if part.driving_problem:
        dp = part.driving_problem
        st.markdown(t("ig_driving", scenario=dp["scenario"], question=dp["question"], answer=dp["model_answer"]))
    if has_project(part):
        pr = part.project
        st.markdown(t("ig_project", title=pr["title"], brief=pr["brief"], deliverable=pr["deliverable"]))
        st.markdown(t("ig_rubric", items=" · ".join(f"{r['criterion']}: {r['description']}" for r in pr["rubric"])))
    st.subheader(t("ig_answer_key"))
    st.dataframe(
        [
            {
                "#": i,
                t("ig_col_question"): q["question"],
                t("ig_col_answer"): q["options"][q["correct"]],
                t("ig_col_why"): q["explanation"],
            }
            for i, q in enumerate(part.knowledge_check["questions"], start=1)
        ],
        hide_index=True,
    )
    st.subheader(t("ig_data_media"))
    data_note = load_course().data_note.replace("{part_id}", part.part_id)
    st.markdown(
        (f"- {data_note}\n" if data_note else "") + t("ig_media", part=part.part_id, edition=part.media_edition)
    )


def _guide_lines(step, ch: ChapterSpec) -> list[str]:
    if step.renderer == "predict":
        return [t("ig_prediction", question=ch.prediction["question"], feedback=ch.prediction["feedback"])]
    if step.renderer == "reflect":
        r = ch.reflection
        return [t("ig_reflection", answer=r["options"][r["correct"]], explanation=r["explanation"])]
    return steps.guide_lines(step, ch)


def run(render_lab: Callable[[str], None], *, hooks: AppHooks | None = None) -> None:
    """Run the course with optional account, editor and assessment callbacks."""
    active = hooks or AppHooks()
    lab_token = _lab.set(render_lab)
    hook_token = _hooks.set(active)
    try:
        _render_app(active)
    finally:
        _hooks.reset(hook_token)
        _lab.reset(lab_token)


def _render_app(hooks: AppHooks) -> None:
    course = load_course()
    st.set_page_config(page_title=course.page_title, page_icon=course.page_icon, layout="wide")
    state.keep_widget_state()
    if hooks.progress:
        hooks.progress(course)
    part, page = sidebar()
    if hooks.account_page and hooks.account_page(course):
        return
    _scroll_to_top_on_change(f"{part.part_id}:{page}")
    if page == OVERVIEW:
        overview(part)
    elif page == CHECK:
        knowledge_check(part)
    elif page == INSTRUCTOR:
        instructor_page(part)
    elif page == PROJECT:
        project_page(part)
    else:
        chapter_page(part, part.chapter(page))
