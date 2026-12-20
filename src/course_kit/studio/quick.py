"""One teacher-facing path from a passage to an editable course and student ZIP."""

import hashlib
import json
import os
import re
from pathlib import Path

import streamlit as st

from course_kit import lesson_builder, quick_course
from course_kit.studio import materials
from course_kit.studio.launch import EDIT_ENV


def digest(*values):
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


def material(example):
    ss = st.session_state
    st.header("1 · Choose your material")
    st.caption("Create one English lesson. Start with a searchable PDF or paste a passage.")
    each, total = materials.limits()
    pdf = materials.uploader(
        f"Lecture PDF · up to {min(each, total)} MB", min(each, total), type=["pdf"], key="quick_pdf"
    )
    if pdf:
        materials.validate([pdf], each, total)
        identity = materials.fingerprint(pdf).hex()
        if ss.get("quick_pdf_id") != identity:
            with st.spinner("Reading the PDF on this computer…"):
                ss.quick_extracted = quick_course.pdf_text(pdf, min(each, total))
            ss.quick_pdf_id = identity
        initial = ss.quick_extracted
        st.caption("Showing up to 20 pages and 24,000 characters. Shorten the passage and check equations.")
    else:
        initial = example["notes"]
    notes_key = "quick_notes_" + digest(initial)
    ss.setdefault(notes_key, initial)
    notes = st.text_area("Passage to teach", height=140, max_chars=24000, key=notes_key)
    if not notes.strip():
        return None
    refresh = st.button("Refresh local models")
    if "quick_models" not in ss or refresh:
        try:
            ss.quick_models = list(lesson_builder.local_models())
        except ValueError:
            ss.quick_models = []
    models = [m for m in ss.quick_models if not m.lower().endswith((":cloud", "-cloud"))]
    manual = "Write it myself"
    if models:
        method = st.selectbox("Draft with", [*models, manual])
        st.caption("Drafting sends only the displayed passage to Ollama on this computer. Choose a local model.")
    else:
        method = manual
        st.caption(
            "You can write the lesson here. For automatic drafting, open [Ollama](https://ollama.com/) "
            "with a downloaded chat model and refresh the list."
        )
    source = digest(notes, method)
    if method != manual:
        if st.button("Draft lesson", type="primary"):
            with st.spinner("Writing the scenes and one practice question…"):
                proposal = quick_course.outline(notes, method)
            ss.quick_proposal = (source, proposal)
        if ss.get("quick_proposal", (None,))[0] != source:
            return None
        return ss.quick_proposal[1]
    matches = not pdf and notes.strip() == example["notes"].strip()
    values = dict(example, alternative="14 m" if example["answer"] == "11 m" else "9 m") if matches else {}
    lines = [line.strip() for line in notes.splitlines() if line.strip()]
    return {**values, "cues": [{"text": line, "pause": 0.5} for line in lines]}


def review(initial):
    st.header("2 · Review the lesson")
    st.caption("Check the facts and the answer before generating. Only these reviewed fields enter your course.")
    prefix = "quick_edit_" + digest(initial)
    draft = {}
    labels = {
        "title": "Lesson title",
        "goal": "Learning goal",
        "question": "Practice question",
        "answer": "Correct answer",
        "alternative": "Another answer",
        "feedback": "Explanation",
    }
    for key, label in labels.items():
        if key == "question":
            st.session_state.setdefault(prefix + "script", "\n".join(c["text"] for c in initial["cues"]))
            text = st.text_area(
                "Narration · one scene per line",
                height=160,
                key=prefix + "script",
            )
            draft["cues"] = [dict(text=line.strip(), pause=0.5) for line in text.splitlines() if line.strip()]
            st.caption("Use 1–12 lines, up to 300 characters each. Write equations as spoken words.")
        st.session_state.setdefault(prefix + key, initial.get(key, ""))
        draft[key] = st.text_input(label, key=prefix + key, max_chars=300).strip()
    from course_kit.studio.guided import illustration

    art = illustration()
    if art:
        for cue in draft["cues"]:
            cue["illustrate"] = True
        st.caption("The selected illustration will appear alongside each scene.")
    return draft, art


def result():
    ss = st.session_state
    root = Path(ss.quick_saved)
    if ss.get("quick_done"):
        st.success("Your course is ready. Open it to edit or use the downloads below.")
        video = root / quick_course.VIDEO
        if video.is_file():
            captions = root / quick_course.CAPTIONS
            st.video(str(video), subtitles={"English": str(captions)})
            st.download_button("Download video", video.read_bytes(), "lesson.mp4", "video/mp4")
            st.download_button("Download captions", captions.read_bytes(), "lesson.vtt", "text/vtt")
        st.download_button("Download student website", (root / "site.zip").read_bytes(), "site.zip", "application/zip")
    else:
        st.warning("The editable course was saved. You can finish it in Build or return to your draft.")
    from course_kit.studio.class_setup import panel

    if st.toggle("Publish my course", key="publish_now_" + str(root)):
        from course_kit.studio.publish import panel as publish_panel

        publish_panel(root, True)
    else:
        panel(root)
    st.text(str(root))
    if st.button("Open course", type="primary"):
        ss.studio_created_course = str(root)
        ss.pop("quick_saved", None)
        st.rerun()
    if st.button("Return to draft"):
        ss.pop("quick_saved", None)
        st.rerun()


def editor(example):
    ss = st.session_state
    initial = material(example)
    if not initial:
        return
    draft, art = review(initial)
    st.header("3 · Choose your output")
    ss.setdefault("quick_video", True)
    video = st.toggle("Include a narrated video", key="quick_video")
    voice = st.selectbox("Voice · American English", list(quick_course.VOICES), disabled=not video, key="quick_voice")
    try:
        lesson_builder.check(draft)
    except ValueError as exc:
        st.info(str(exc))
        return
    numbers = re.findall(r"\d+(?:[.,]\d+)?", draft["answer"])
    if numbers and numbers == re.findall(r"\d+(?:[.,]\d+)?", draft["alternative"]):
        st.warning("Both answers contain the same numbers. Make sure only one answer is correct.")
        if not st.checkbox(
            "I checked that these choices have different meanings", key="quick_confirm_" + digest(draft)
        ):
            return
    if video:
        token = digest(draft["cues"][0]["text"], voice)
        st.caption("Preview the first scene. A change to this line or voice needs a new preview.")
        allow = st.checkbox(
            "Allow first-time downloads of video tools and voice files if missing",
            help="This can take several minutes and several GB. The lesson text stays on this computer.",
        )
        if st.button("Preview narration"):
            with st.spinner("Preparing the selected voice and reading the first scene…"):
                sound = quick_course.preview(draft, voice, allow_setup=allow)
            ss.quick_sample = (token, sound)
        if ss.get("quick_sample", (None,))[0] != token:
            return
        st.audio(ss.quick_sample[1], format="audio/wav")
    st.caption(
        "Generate a new project in your Course Kit folder and a student website. "
        + ("Studio will narrate all scenes and render a draft MP4 locally." if video else "Text and questions only.")
    )
    if st.button("Generate course", type="primary"):
        ss.quick_done = False
        with st.status("Generating your course…", expanded=True) as progress:

            def notify(label, root):
                ss.quick_saved = str(root)
                progress.write(label)

            try:
                quick_course.generate(draft, voice, Path.home() / "Course Kit", notify, art, video=video)
            except (ValueError, RuntimeError, OSError) as exc:
                progress.update(label="Generation stopped", state="error")
                ss.quick_failure = str(exc)
            else:
                ss.quick_done = True
                progress.update(label="Course ready", state="complete")
        if "quick_saved" in ss:
            st.rerun()
        st.error(ss.pop("quick_failure"))


def wizard(example):
    if os.environ.get(EDIT_ENV) != "1":
        return
    ss = st.session_state
    try:
        if "quick_saved" in ss:
            # Preserve the hidden review widgets while downloads are displayed.
            for key in list(ss):
                if key.startswith("quick_edit_") or key in ("quick_video", "quick_voice"):
                    ss[key] = ss[key]
            if "quick_failure" in ss:
                st.error(ss.quick_failure)
            result()
            with st.expander("Your material"):
                material(example)
            return
        ss.pop("quick_failure", None)
        editor(example)
    except (ValueError, RuntimeError, OSError, ImportError) as exc:
        st.error(str(exc))
