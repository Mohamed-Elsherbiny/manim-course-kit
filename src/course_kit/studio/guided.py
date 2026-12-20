"""Reviewable, local-first course creation and static delivery in Studio."""

import json
import os
import tempfile
from importlib.util import find_spec
from itertools import zip_longest
from pathlib import Path

import streamlit as st

from course_kit import art_library, lesson_builder, static_site

ss = st.session_state


def restore():
    with st.expander("Resume a downloaded lesson script"):
        file = st.file_uploader("Lesson script", type=["json"])
        if file and st.button("Restore script and replace this draft"):
            try:
                if file.size > 200000:
                    raise ValueError("Choose a lesson script under 200 KB.")
                saved = json.loads(file.getvalue())
                lesson_builder.check(saved)
            except ValueError as exc:
                st.error(str(exc))
                return
            for key in lesson_builder.FIELDS:
                ss[("draft_" if key in ("title", "goal") else "guide_") + key] = saved[key]
            ss["draft_notes"] = ""
            ss.pop("proposed_lines", None)
            replace(saved["cues"])


def setup():
    mode = lesson_builder.chat_mode()
    if mode == "manual":
        st.caption("Manual mode · model connections are disabled for this guided lesson.")
        return None
    choices = ["My own notes", "Ollama", "Local chat server"]
    if mode == "standard":
        choices.append("Remote chat server")
    choice = st.selectbox("Draft narration with", choices)
    with st.expander("Setup and privacy"):
        for package in ("manim", "kokoro", "markitdown", "jinja2"):
            st.text(f"{package} · " + ("installed" if find_spec(package) else "optional dependency missing"))
        if hasattr(os, "sysconf") and "SC_AVPHYS_PAGES" in os.sysconf_names:
            free = os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
            if free > 0:
                st.caption(f"Free physical memory reported by this computer · {free / 2**30:.1f} GiB")
        st.caption(
            "Local drafting needs a running server and a downloaded model. "
            "The first model and voice downloads require internet. Check model size against available memory. "
            "Rendering needs Manim. Text-only lessons need neither video nor voice tools."
        )
    if choice == "My own notes":
        return None
    remote = choice == "Remote chat server"
    endpoint = lesson_builder.OLLAMA
    if choice != "Ollama":
        endpoint = st.text_input(
            "Chat completions URL", value="" if remote else "http://127.0.0.1:8080/v1/chat/completions"
        )
    if choice == "Ollama" and st.button("Check downloaded models"):
        ss.pop("downloaded_models", None)
        ss.downloaded_models = lesson_builder.local_models()
    if choice == "Ollama" and "downloaded_models" in ss:
        installed = ss.downloaded_models
        if not installed:
            st.info("Download a chat model in Ollama, then check again. Manual authoring is available now.")
            return None
        model = st.selectbox("Downloaded model", list(installed))
        st.caption(f"On disk · {installed[model] / 2**30:.2f} GiB. Memory use depends on context size.")
    else:
        model = st.text_input("Model", placeholder="Model name on your server")
    st.caption("Only the reviewed text goes to this server. A local server may itself use a cloud model.")
    if remote:
        st.warning(
            "The remote provider receives your prompt and may charge for use. "
            "Bind COURSE_KIT_AUTHOR_KEY to COURSE_KIT_AUTHOR_ENDPOINT privately."
        )
        if not st.checkbox("I approve sending the displayed text to this provider"):
            return None
    options = dict(model=model, endpoint=endpoint, remote=remote)
    if st.button("Check text model", disabled=not model.strip() or not endpoint.strip()):
        st.success(lesson_builder.probe_chat(**options))
    st.caption("The optional check sends only a fixed READY prompt. No lesson text is included.")
    return options


def illustration():
    library = Path.home() / "Course Kit" / "Illustrations"
    with st.expander("Illustration library"):
        upload = st.file_uploader("Add PNG or simple SVG, including Canva exports", type=["png", "svg"])
        if upload:
            name = st.text_input("Illustration title")
            source = st.text_input("Artist or source")
            rights = st.text_input("Reuse permission")
            if st.button("Save to my library"):
                art_library.add(library, name, source, rights, Path(upload.name).suffix[1:].lower(), upload.getvalue())
                st.success("Saved on this computer.")
        query = st.text_input("Search by title, source or rights")
        found = dict(art_library.search(library, query))
        chosen = st.selectbox(
            "Use in this lesson",
            [None, *found],
            format_func=lambda p: f"{found[p]['name']} · {found[p]['sha256'][:8]}" if p else "No illustration",
        )
        if chosen:
            meta = found[chosen]
            st.text(f"{meta['source']} · {meta['rights']}")
            if meta["format"] == "png":
                st.image((chosen / "art.png").read_bytes(), width=250)
        return chosen


def timeline():
    st.header("3 · Review your scenes")
    rows = ss.get("timeline", [])
    if not rows:
        st.info("Start with your notes or generate an outline above.")
        return []
    rev = ss.get("timeline_rev", 0)
    edited = []
    preview = []
    offset = 0.0
    art = illustration()
    for i, cue in enumerate(rows):
        with st.container(border=True):
            text = st.text_area(f"Scene {i + 1}", cue["text"], key=f"scene_{rev}_{i}")
            a, b = st.columns(2)
            pause = a.number_input("Minimum hold (s)", 0.3, 12.0, float(cue["pause"]), 0.1, key=f"hold_{rev}_{i}")
            show = b.checkbox(
                "Illustrate", value=bool(cue.get("illustrate")) and bool(art), key=f"art_{rev}_{i}", disabled=not art
            )
            end = offset + max(pause + 0.6, len(text.split()) / 2.15 + 0.6)
            st.caption(f"Estimated {offset:.1f}–{end:.1f} s · recorded speech may extend the scene")
            preview.append(dict(start=offset, end=end, text=text.strip()))
            offset = end
            edited.append(dict(text=text.strip(), pause=pause, illustrate=show))
    if edited != [dict({"illustrate": False}, **row) for row in rows]:
        ss.scene_history = [*ss.get("scene_history", [])[-9:], rows]
    ss.timeline = edited
    pick = st.selectbox("Scene to move or remove", range(1, len(rows) + 1)) - 1
    cols = st.columns(4)
    if cols[0].button("Move up", disabled=pick == 0):
        move = edited.copy()
        move[pick - 1], move[pick] = move[pick], move[pick - 1]
        replace(move)
    if cols[1].button("Remove", disabled=len(edited) == 1):
        replace(edited[:pick] + edited[pick + 1 :])
    if cols[2].button("Add scene", disabled=len(edited) >= 12):
        replace([*edited, dict(text="", pause=0.5)])
    if cols[3].button("Undo", disabled=not ss.get("scene_history")):
        replace(ss.scene_history.pop(), save=False)
    down, duplicate = st.columns(2)
    if down.button("Move down", disabled=pick == len(edited) - 1):
        move = edited.copy()
        move[pick + 1], move[pick] = move[pick], move[pick + 1]
        replace(move)
    if duplicate.button("Duplicate scene", disabled=len(edited) >= 12):
        replace([*edited[: pick + 1], edited[pick].copy(), *edited[pick + 1 :]])
    if all(c["text"] for c in preview):
        from course_kit.video.package import build_vtt

        with st.expander(f"Preview estimated captions · {offset:.1f} s"):
            st.caption("Draft timings only. Publish the measured captions after rendering.")
            captions = build_vtt(preview)
            st.code(captions, language="text")
            st.download_button("Download draft captions", captions, "draft.vtt", "text/vtt")
    return edited, art


def replace(rows, save=True):
    if save and ss.get("timeline"):
        ss.scene_history = [*ss.get("scene_history", [])[-9:], ss.timeline]
    ss.timeline = rows
    ss.timeline_rev = ss.get("timeline_rev", 0) + 1
    st.rerun()


def editor(draft):
    try:
        _editor(draft)
    except (OSError, ValueError, ImportError) as err:
        st.error(str(err))


def _editor(draft):
    st.header("2 · Draft the lesson")
    notes = draft["notes"]
    upload = st.file_uploader("Optional lecture file", type=["pdf", "pptx", "docx", "md", "txt"])
    if upload:
        if upload.size > 25 * 1024**2:
            st.error("Choose a file up to 25 MB.")
            return
        if st.button("Extract text locally"):
            ext = Path(upload.name).suffix.lower()
            if ext in [".md", ".txt"]:
                text = upload.getvalue().decode("utf-8-sig")
            elif ext == ".pdf":
                from pdfminer.high_level import extract_text

                try:
                    text = extract_text(upload).replace("\x0c", "\n").strip()
                except Exception:
                    st.error("Could not read the PDF. Paste its text in Teaching notes instead.")
                    return
                if not text:
                    st.warning("No text found. Use a searchable PDF or paste the text.")
                    return
            else:
                from markitdown import MarkItDown

                with tempfile.TemporaryDirectory() as tmp:
                    file = Path(tmp) / ("notes" + ext)
                    file.write_bytes(upload.getvalue())
                    try:
                        text = MarkItDown(enable_plugins=False).convert(str(file)).text_content
                    except Exception:
                        st.error("Could not read this file. Paste its text in Teaching notes instead.")
                        return
            ss["extract_" + upload.file_id] = text
        key = "extract_" + upload.file_id
        if key in ss:
            notes += "\n" + st.text_area("Choose the passage to include", key=key)
    provider = setup()
    if st.button("Use one scene per line"):
        lines = [line.strip() for line in notes.splitlines() if line.strip()]
        if not 1 <= len(lines) <= 12:
            raise ValueError("Choose 1–12 nonempty lines. You can shorten them in the timeline.")
        replace([dict(text=line, pause=0.5) for line in lines])
    if provider:
        direction = st.text_input("Instructions for the draft or revision")
        source = notes
        if ss.get("timeline") and st.checkbox("Revise the current scenes"):
            source = "\n".join(c["text"] for c in ss.timeline)
        prompt = f"{draft['title']}\n{draft['goal']}\n{direction}\n{source}"
        with st.expander("Text to send"):
            st.text(prompt)
        if st.button("Request a proposed outline"):
            with st.spinner("Waiting for the selected model"):
                ss.proposed_lines = lesson_builder.suggest(prompt, **provider)
        if ss.get("proposed_lines"):
            st.caption("Review the proposed scenes. Check the facts and delete any formatting before saving.")
            current = ss.get("timeline", [])
            proposed = ss.proposed_lines
            for index, (previous, line) in enumerate(zip_longest(current, proposed), 1):
                if previous and previous["text"] == line:
                    st.caption(f"Scene {index} · unchanged")
                else:
                    before, after = st.columns(2)
                    before.text(f"Scene {index} · current")
                    before.text(previous["text"] if previous else "New scene")
                    after.text("Proposed")
                    after.text(line or "Remove this scene")
            accept, discard = st.columns(2)
            if discard.button("Discard proposal"):
                ss.pop("proposed_lines")
                st.rerun()
            if accept.button("Use proposed scenes"):
                ss.pop("proposed_lines")
                replace(
                    [
                        dict(current[i] if i < len(current) else {"pause": 0.5}, text=line)
                        for i, line in enumerate(proposed)
                    ]
                )
    result = timeline()
    if not result:
        return
    rows, art = result
    st.header("4 · Check understanding")
    for field, label in [
        ("question", "Question"),
        ("answer", "Correct answer"),
        ("alternative", "Another answer"),
        ("feedback", "Explanation after answering"),
    ]:
        draft[field] = st.text_input(label, key="guide_" + field, value=ss.get("draft_" + field, ""))
    draft.pop("notes")
    draft["cues"] = rows
    st.caption(
        "Save a new English course under ~/Course Kit. Open Build to create the video after review. "
        "The script download excludes artwork and source files."
    )
    st.download_button("Download editable script", json.dumps(draft, indent=2), "lesson.json", "application/json")
    if st.button("Approve and save course", type="primary"):
        root = lesson_builder.create(draft, Path.home() / "Course Kit", art)
        ss.studio_created_course = str(root)
        ss.studio_message = ("success", f"Saved to {root}. Enable editing for this course to build the video.")
        st.rerun()


def review_playback(chapters):
    """Use only the packaged recording, with measured offsets and verified caption text."""
    from course_kit.authoring.artifacts import captions_match, read_timing, timing_mismatches

    ready = [ch for ch, _ in chapters if all(p.is_file() for p in (ch.video_path, ch.timing_path, ch.caption_path))]
    if not ready or not st.checkbox("Review rendered scenes"):
        return
    index = st.selectbox("Recorded chapter", range(len(ready)), format_func=lambda i: ready[i].title)
    ch = ready[index]
    timing = read_timing(ch.timing_path)
    if timing_mismatches(ch, timing) or not captions_match(ch, timing):
        st.warning("The chapter or captions have changed. Rebuild before reviewing.")
        return
    cues = timing["cues"]
    if not cues:
        return
    labels = [f"{c['start']:.1f}–{c['end']:.1f} s · {c['text']}" for c in cues]
    pick = st.selectbox("Jump to recorded scene", range(len(labels)), format_func=labels.__getitem__)
    if ch.video_path.stat().st_size > 150 * 1024**2:
        st.info("Open this large recording in a local player at the selected time.")
        return
    st.video(str(ch.video_path), start_time=int(cues[pick]["start"]), subtitles=str(ch.caption_path))
    st.caption("Playback starts at the preceding whole second. Caption times follow the recorded narration.")


def share(root, editing):
    st.caption(
        "Download a site for a static host. Hosting and bandwidth may cost money. "
        "Activities become prompts. Python labs, grading and student records stay in the app."
    )
    try:
        chapters = list(static_site.chapters(root))
        for ch, tasks in chapters:
            st.text(f"{ch.title} · " + (" / ".join(tasks) or ch.objective))
        report = static_site.delivery_plan(root)
        size = report["media_bytes"]
        st.caption(f"Video and captions · {size / 1024**2:.1f} MiB across {len(chapters)} chapters")
        with st.expander("Review publishing requirements and practice prompts"):
            for item in report["chapters"]:
                if item["missing_or_empty"]:
                    missing = ", ".join(item["missing_or_empty"])
                    st.text(f"{item['part']}/{item['chapter']} · missing or empty: {missing}")
            st.caption("Export also checks timing and captions. Review both draft prompts per chapter.")
            st.download_button("Save media plan", json.dumps(report, indent=2), "media-plan.json", "application/json")
            cards = static_site.practice_cards(root)
            st.download_button("Save practice cards", json.dumps(cards, indent=2), "cards.json", "application/json")
        review_playback(chapters)
        media = st.radio("Include", ["Text and questions", "Video and captions"])
        if media == "Video and captions" and size > 150 * 1024**2:
            st.info("For large courses use course-kit site with a media profile or choose text only.")
            return
        if editing and st.button("Prepare website"):
            with tempfile.TemporaryDirectory() as folder:
                out = Path(folder) / "site.zip"
                static_site.export(root, out, media="text" if media == "Text and questions" else "bundled")
                st.download_button("Download website", out.read_bytes(), "site.zip", "application/zip")
        elif not editing:
            st.info("Enable editing to prepare the website.")
    except (OSError, ValueError, KeyError) as exc:
        st.error(str(exc))
