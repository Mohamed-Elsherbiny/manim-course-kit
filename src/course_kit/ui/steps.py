"""Chapter steps of the lesson shell beyond Predict → Watch → Explore → Reflect.

Each pedagogical strategy (``content_schema.STRATEGY_SPECS``) lists the steps of a chapter page;
:mod:`course_kit.ui.app` draws the four original steps and this module the others: written
answers checked against a model answer, an inquiry question, a worked example revealed step by
step, independent practice with hints, a problem statement, a project milestone and a mastery
check. Every answer stays in the browser session; nothing is graded by an AI or stored.
"""

from __future__ import annotations

from collections.abc import Callable

import streamlit as st

from course_kit.content_schema import DEFAULT_MASTERY_THRESHOLD, Step, Strategy
from course_kit.registry import ChapterSpec, PartSpec

from . import state
from .i18n import t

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


RENDERERS: dict[str, Callable[[PartSpec, ChapterSpec, Step, str], None]] = {
    "respond": respond,
    "ask": ask,
    "worked_example": worked_example,
    "practice": practice,
    "problem": problem,
    "milestone": milestone,
    "mastery": mastery,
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
    return []


def _answers(questions) -> str:
    return " · ".join(f"{i}. {q['options'][q['correct']]}" for i, q in enumerate(questions, start=1))
