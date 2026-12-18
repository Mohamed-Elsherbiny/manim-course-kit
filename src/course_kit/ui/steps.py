"""Chapter steps of the lesson shell beyond Predict → Watch → Explore → Reflect.

Each pedagogical strategy (``content_schema.STRATEGY_SPECS``) lists the steps of a chapter page;
:mod:`course_kit.ui.app` draws the four original steps and this module the others: written
answers checked against a model answer, an inquiry question, a worked example revealed step by
step, independent practice with hints, a problem statement, a project milestone and a mastery
check. Every answer stays in the browser session; nothing is graded by an AI or stored.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import streamlit as st

from course_kit.content_schema import DEFAULT_MASTERY_THRESHOLD, Step, Strategy
from course_kit.registry import ChapterSpec, PartSpec

from . import state
from .i18n import t, table

ss = st.session_state
RATINGS = ("yes", "partly", "no")
ICONS = {
    "predict": ":material/psychology_alt:",
    "ask": ":material/help:",
    "problem": ":material/extension:",
    "watch": ":material/smart_display:",
    "present": ":material/smart_display:",
    "observe": ":material/smart_display:",
    "compare": ":material/smart_display:",
    "learn": ":material/smart_display:",
    "explore": ":material/science:",
    "test": ":material/science:",
    "investigate": ":material/science:",
    "apply": ":material/science:",
    "reflect": ":material/rate_review:",
    "explain": ":material/edit_note:",
    "conclude": ":material/edit_note:",
    "solve": ":material/edit_note:",
    "study": ":material/menu_book:",
    "practice": ":material/fitness_center:",
    "milestone": ":material/flag:",
    "master": ":material/workspace_premium:",
    "code": ":material/code:",
}
# The overview texts of the original four steps keep their keys.
_HOW = {"predict": "step_predict", "watch": "step_watch", "present": "step_present", "explore": "step_explore",
        "reflect": "step_reflect"}  # fmt: skip


def key(ch: ChapterSpec, name: str) -> str:
    """Session key of a step widget; every key of a chapter's steps starts with ``step_<chapter>_``."""
    return f"step_{ch.id}_{name}"


def mastered_key(ch: ChapterSpec) -> str:
    return f"{ch.part_id}:{ch.id}:mastered"


def visible(strategy: Strategy, ch: ChapterSpec) -> list[Step]:
    """The steps of a chapter page: optional steps only when the chapter sets their fields."""
    return [s for s in strategy.steps if not s.optional or all(_set(getattr(ch, f)) for f in s.fields)]


def _set(value) -> bool:
    return value not in ({}, (), None)


def label(step: Step) -> str:
    """The step's label, with the teacher edition's *Present* for videos."""
    return "present" if step.renderer == "watch" and state.teacher_mode() else step.label


def how(step: Step) -> str:
    name = label(step)
    return t(_HOW.get(name, f"how_{name}"))


def heading(n: int, step: Step, part: PartSpec, ch: ChapterSpec) -> str:
    name = label(step)
    text = f"{ICONS[name]} {t('step_title', n=n, name=t(f'step_name_{name}'))}"
    if step.renderer == "explore":
        text += t("step_activity", activity=ch.activity_id, title=part.activities[ch.activity_id]["title"])
    return text


# --------------------------------------------------------------------------- shared widgets


def choice_question(key_: str, q: dict, *, graded: bool, button: str) -> None:
    state.register(key_)
    st.radio(q["question"], range(len(q["options"])), format_func=lambda i: q["options"][i], key=key_, index=None)
    done_key = f"{key_}_done"
    state.init(done_key, False)
    if st.button(button, key=f"{key_}_btn", disabled=ss.get(key_) is None):
        ss[done_key] = True
    if ss[done_key] and ss.get(key_) is not None:
        if graded:
            if ss[key_] == q["correct"]:
                st.success(t("correct_prefix") + q["explanation"])
            else:
                st.error(t("not_quite", answer=q["options"][q["correct"]]) + q["explanation"])
        else:
            st.info(q["feedback"], icon=":material/lightbulb:")


def written_response(key_: str, response: dict, *, compare: str = "") -> None:
    """Write first, then reveal the model answer and check yourself against its criteria."""
    st.markdown(response["prompt"])
    state.init(key_, "")
    st.text_area(t("your_answer"), key=key_)
    shown = f"{key_}_shown"
    state.init(shown, False)
    if st.button(t("reveal_model"), key=f"{key_}_btn", disabled=not str(ss.get(key_, "")).strip()):
        ss[shown] = True
    if not ss[shown]:
        return
    if compare:
        st.caption(compare)
    st.info(t("model_answer", text=response["model_answer"]), icon=":material/lightbulb:")
    criteria = response.get("criteria") or []
    if criteria:
        st.markdown(t("self_check"))
        for i, criterion in enumerate(criteria):
            state.init(f"{key_}_c{i}", False)
            st.checkbox(criterion, key=f"{key_}_c{i}")
    state.register(f"{key_}_rating")
    st.radio(t("self_rating"), RATINGS, format_func=lambda r: t(f"rating_{r}"), key=f"{key_}_rating", index=None,
             horizontal=True)  # fmt: skip


# --------------------------------------------------------------------------- steps


def respond(part: PartSpec, ch: ChapterSpec, step: Step, title: str) -> None:
    field = step.fields[0]
    compare = ""
    if field == "explanation" and ch.prediction and ss.get(f"pred_{ch.id}") is not None:
        compare = t("your_prediction", answer=ch.prediction["options"][ss[f"pred_{ch.id}"]])
    with st.container(border=True):
        st.subheader(title)
        written_response(key(ch, field), getattr(ch, field), compare=compare)


def ask(part: PartSpec, ch: ChapterSpec, step: Step, title: str) -> None:
    with st.container(border=True):
        st.subheader(title)
        st.markdown(t("inquiry_question", text=ch.inquiry["question"]))
        choice_question(f"pred_{ch.id}", ch.prediction, graded=False, button=t("lock_hypothesis"))


def worked_example(part: PartSpec, ch: ChapterSpec, step: Step, title: str) -> None:
    we = ch.worked_example
    shown_key = key(ch, "we_shown")
    state.init(shown_key, 1)
    shown = min(ss[shown_key], len(we["steps"]) + 1)
    with st.container(border=True):
        st.subheader(title)
        st.markdown(we["problem"])
        for i, s in enumerate(we["steps"][:shown], start=1):
            st.markdown(f"**{i}. {s.get('title', '')}**" if s.get("title") else f"**{i}.**")
            st.markdown(s["work"])
            if s.get("why"):
                st.caption(t("why", text=s["why"]))
        if shown < len(we["steps"]):
            st.button(t("next_step"), key=f"{shown_key}_next", on_click=_more, args=(shown_key,),
                      icon=":material/arrow_downward:")  # fmt: skip
        elif shown == len(we["steps"]):
            st.button(t("show_answer"), key=f"{shown_key}_answer", on_click=_more, args=(shown_key,))
        else:
            st.success(t("answer_label", text=we["answer"]))


def _more(shown_key: str) -> None:
    ss[shown_key] = ss.get(shown_key, 1) + 1


def practice(part: PartSpec, ch: ChapterSpec, step: Step, title: str) -> None:
    with st.container(border=True):
        st.subheader(title)
        st.caption(t("practice_intro"))
        for i, q in enumerate(ch.practice):
            if i:
                st.divider()
            choice_question(key(ch, f"practice_{i}"), q, graded=True, button=t("check_answer"))
            if q.get("hint"):
                with st.expander(t("hint"), icon=":material/tips_and_updates:"):
                    st.markdown(q["hint"])


def problem(part: PartSpec, ch: ChapterSpec, step: Step, title: str) -> None:
    with st.container(border=True):
        st.subheader(title)
        st.markdown(ch.problem["statement"])
        if ch.problem.get("prompts"):
            st.markdown("\n".join(f"- {p}" for p in ch.problem["prompts"]))
        state.init(key(ch, "problem_notes"), "")
        st.text_area(t("problem_notes"), key=key(ch, "problem_notes"))


def milestone(part: PartSpec, ch: ChapterSpec, step: Step, title: str) -> None:
    m = ch.milestone
    with st.container(border=True):
        st.subheader(title)
        st.markdown(t("milestone_task", text=m["task"]))
        for i, item in enumerate(m["checklist"]):
            state.init(key(ch, f"ms_{i}"), False)
            st.checkbox(item, key=key(ch, f"ms_{i}"))
        if m.get("deliverable"):
            st.caption(t("deliverable", text=m["deliverable"]))
        state.init(key(ch, "ms_notes"), "")
        st.text_area(t("milestone_notes"), key=key(ch, "ms_notes"))


def milestone_progress(ch: ChapterSpec) -> tuple[int, int]:
    items = ch.milestone.get("checklist", [])
    return sum(bool(ss.get(key(ch, f"ms_{i}"))) for i in range(len(items))), len(items)


def threshold(ch: ChapterSpec) -> float:
    return float(ch.mastery.get("threshold", DEFAULT_MASTERY_THRESHOLD))


def mastery(part: PartSpec, ch: ChapterSpec, step: Step, title: str) -> None:
    questions = ch.mastery["questions"]
    base = key(ch, "mastery")
    percent = f"{threshold(ch):.0%}"
    with st.container(border=True):
        st.subheader(title)
        st.caption(t("mastery_intro", percent=percent))
        with st.form(f"{base}_form"):
            for i, q in enumerate(questions):
                state.register(f"{base}_q{i}")
                st.radio(f"{i + 1}. {q['question']}", range(len(q["options"])),
                         format_func=lambda j, q=q: q["options"][j], key=f"{base}_q{i}", index=None)  # fmt: skip
            submitted = st.form_submit_button(t("mastery_submit"), type="primary")
        if submitted:
            score = sum(ss.get(f"{base}_q{i}") == q["correct"] for i, q in enumerate(questions)) / len(questions)
            ss[f"{base}_score"] = score
            if score >= threshold(ch):
                ss[mastered_key(ch)] = True
        score = ss.get(f"{base}_score")
        if score is None:
            return
        if score >= threshold(ch):
            st.success(t("mastery_passed", score=f"{score:.0%}"))
            for i, q in enumerate(questions, start=1):
                st.caption(f"{i}. {q['explanation']}")
        else:
            st.error(t("mastery_failed", score=f"{score:.0%}", percent=percent))
            st.info(t("mastery_remediation", text=ch.mastery["remediation"]), icon=":material/replay:")
            st.button(t("mastery_retry"), key=f"{base}_retry", on_click=_retry_mastery, args=(ch,),
                      icon=":material/replay:")  # fmt: skip


def _retry_mastery(ch: ChapterSpec) -> None:
    state.clear_prefix(key(ch, "mastery_"))


# --------------------------------------------------------------------------- coding exercises


def code_generation_key(ch: ChapterSpec) -> str:
    """Bumped by a chapter reset so the editors start again from the starter code."""
    return f"code_gen_{ch.id}"


def code_passed(ch: ChapterSpec) -> int:
    return sum(bool(ss.get(key(ch, f"code_{ex['id']}_passed"))) for ex in ch.exercises)


@st.cache_data(show_spinner=False, max_entries=64)
def _encoded_files(root: str, refs: tuple[str, ...], stamp: tuple[int, ...]) -> dict[str, str]:
    import base64

    from course_kit.exercises import data_files

    files = data_files(Path(root), {"data": list(refs)})
    return {name: base64.b64encode(content).decode("ascii") for name, content in files.items()}


def _files(root: Path, ex: dict) -> dict[str, str]:
    from course_kit.content_schema import resolve_exercise_data

    refs = tuple(ex.get("data", ()))
    stamp = tuple(resolve_exercise_data(root, r).stat().st_mtime_ns for r in refs)
    return _encoded_files(str(root), refs, stamp)


def _runner_labels() -> dict[str, str]:
    names = ("run", "check", "stop", "reset", "loading", "packages", "running", "output", "error", "passed",
             "failed", "stopped", "load_failed", "figure")  # fmt: skip
    return {name: t(f"code_{name}") for name in names}


def _exercise(course, ch: ChapterSpec, ex: dict) -> None:
    from course_kit.exercises import RUNNER, check_names

    from .code_runner import code_runner
    from .extensions import _hooks

    base = key(ch, f"code_{ex['id']}")
    ss.setdefault(f"{base}_code", ex["starter"])
    st.markdown(f"**{ex['title']}**")
    st.markdown(ex["prompt"])
    ui_key = f"{base}_ui{ss.get(code_generation_key(ch), 0)}"
    hooks = _hooks.get()
    editor_args = dict(
        key=ui_key,
        storage_key=f"{course.course_id}:{ui_key}",
        code=ss[f"{base}_code"],
        starter=ex["starter"],
        tests=ex["tests"],
        names=check_names(ex["tests"]),
        runner=RUNNER,
        files=_files(course.root, ex),
        packages=list(ex.get("packages", ())),
        pyodide_url=course.pyodide_url,
        labels=_runner_labels(),
    )
    if hooks.editor:
        value = hooks.editor(course, ch, ex, **editor_args)
    else:
        value = code_runner(**editor_args)
    if isinstance(value, dict) and value.get("event") and value["event"] != ss.get(f"{base}_event"):
        record_code_event(ch, ex, value)
    attempts = ss.get(f"{base}_attempts", 0)
    status = st.empty()  # always present, so the editors below keep their positions (no remount)
    if ss.get(f"{base}_passed"):
        status.success(t("code_status_passed"), icon=":material/check_circle:")
    elif attempts:
        status.warning(t("code_status_progress", score=ss.get(f"{base}_score", 0), total=ss.get(f"{base}_total", 0)))
    if ex.get("hints"):
        with st.expander(t("code_hints", n=len(ex["hints"])), icon=":material/tips_and_updates:"):
            st.markdown("\n".join(f"{i}. {h}" for i, h in enumerate(ex["hints"], start=1)))
    if attempts or state.teacher_mode():
        with st.expander(t("code_solution"), icon=":material/key:"):
            st.code(ex["solution"], language="python")
    else:
        st.caption(t("code_solution_locked"))
    if hooks.after_exercise:
        hooks.after_exercise(course, ch, ex)


def record_code_event(ch: ChapterSpec, ex: dict, value: dict) -> None:
    """Keep a code-runner event in the session: the code, and for a check its score."""
    base = key(ch, f"code_{ex['id']}")
    ss[f"{base}_event"] = value["event"]
    if isinstance(value.get("code"), str):
        ss[f"{base}_code"] = value["code"]
    if value.get("action") == "check":
        ss[f"{base}_attempts"] = ss.get(f"{base}_attempts", 0) + 1
        ss[f"{base}_score"] = int(value.get("score") or 0)
        ss[f"{base}_total"] = int(value.get("total") or 0)
        if value.get("passed"):
            ss[f"{base}_passed"] = True


def code(part: PartSpec, ch: ChapterSpec, step: Step, title: str) -> None:
    from course_kit.exercises import notebook_text
    from course_kit.registry import load_course

    course = load_course()
    with st.container(border=True):
        st.subheader(title)
        st.caption(t("code_intro"))
        for i, ex in enumerate(ch.exercises):
            if i:
                st.divider()
            _exercise(course, ch, ex)
        st.divider()
        c1, c2 = st.columns(2)
        c1.download_button(t("code_download"), notebook_text(course.root, ch, table()),
                           file_name=f"{ch.id}_exercises.ipynb", mime="application/x-ipynb+json",
                           key=key(ch, "code_notebook"), on_click="ignore", icon=":material/download:")  # fmt: skip
        if state.teacher_mode():
            solutions = notebook_text(course.root, ch, table(), solutions=True)
            c2.download_button(t("code_download_solutions"), solutions, file_name=f"{ch.id}_solutions.ipynb",
                               mime="application/x-ipynb+json", key=key(ch, "code_solutions"), on_click="ignore",
                               icon=":material/download:")  # fmt: skip


RENDERERS: dict[str, Callable[[PartSpec, ChapterSpec, Step, str], None]] = {
    "respond": respond,
    "ask": ask,
    "worked_example": worked_example,
    "practice": practice,
    "problem": problem,
    "milestone": milestone,
    "mastery": mastery,
    "code": code,
}


# --------------------------------------------------------------------------- progress summary and guide


def summary_lines(step: Step, ch: ChapterSpec) -> list[str]:
    """Progress-summary lines of a step beyond the original four (session answers only)."""
    name = t(f"step_name_{step.label}")
    if step.renderer == "ask":
        pred = ss.get(f"pred_{ch.id}")
        return [t("pm_hypothesis", answer=ch.prediction["options"][pred] if pred is not None else t("pm_not_answered"))]
    if step.renderer == "respond":
        k = key(ch, step.fields[0])
        text = str(ss.get(k, "")).strip() or t("pm_not_answered")
        rating = ss.get(f"{k}_rating")
        return [
            t("pm_response", name=name, answer=text) + (t("pm_rating", rating=t(f"rating_{rating}")) if rating else "")
        ]
    if step.renderer == "practice":
        score = sum(ss.get(key(ch, f"practice_{i}")) == q["correct"] for i, q in enumerate(ch.practice))
        return [t("pm_practice", score=score, total=len(ch.practice))]
    if step.renderer == "problem":
        notes = str(ss.get(key(ch, "problem_notes"), "")).strip()
        return [t("pm_notes", name=name, text=notes)] if notes else []
    if step.renderer == "milestone":
        done, total = milestone_progress(ch)
        lines = [t("pm_milestone", done=done, total=total)]
        notes = str(ss.get(key(ch, "ms_notes"), "")).strip()
        return lines + ([t("pm_notes", name=name, text=notes)] if notes else [])
    if step.renderer == "mastery":
        score = ss.get(key(ch, "mastery_score"))
        if score is None and not ss.get(mastered_key(ch)):
            return [t("pm_mastery_none")]
        status = t("pm_mastered") if ss.get(mastered_key(ch)) else t("pm_not_mastered")
        return [t("pm_mastery", score=f"{(score or 0):.0%}" if score is not None else "—", status=status)]
    if step.renderer == "code":
        return [t("pm_code", done=code_passed(ch), total=len(ch.exercises))]
    return []


def guide_lines(step: Step, ch: ChapterSpec) -> list[str]:
    """Instructor-guide lines (answer keys and model answers) of a step beyond the original four."""
    if step.renderer == "ask":
        return [t("ig_inquiry", question=ch.inquiry["question"]),
                t("ig_prediction", question=ch.prediction["question"], feedback=ch.prediction["feedback"])]  # fmt: skip
    if step.renderer == "respond":
        r = getattr(ch, step.fields[0])
        return [t("ig_model", name=t(f"step_name_{step.label}"), prompt=r["prompt"], answer=r["model_answer"])]
    if step.renderer == "worked_example":
        we = ch.worked_example
        return [t("ig_worked", problem=we["problem"], steps=len(we["steps"]), answer=we["answer"])]
    if step.renderer == "practice":
        return [t("ig_practice", answers=_answers(ch.practice))]
    if step.renderer == "problem":
        return [t("ig_problem", text=ch.problem["statement"])]
    if step.renderer == "milestone":
        m = ch.milestone
        return [t("ig_milestone", task=m["task"], items=" · ".join(m["checklist"]))]
    if step.renderer == "mastery":
        return [t("ig_mastery", percent=f"{threshold(ch):.0%}", answers=_answers(ch.mastery["questions"]),
                  remediation=ch.mastery["remediation"])]  # fmt: skip
    if step.renderer == "code":
        return [t("ig_code", items=" · ".join(ex["title"] for ex in ch.exercises))]
    return []


def _answers(questions) -> str:
    return " · ".join(f"{i}. {q['options'][q['correct']]}" for i, q in enumerate(questions, start=1))
