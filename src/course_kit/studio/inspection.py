"""Read-only evidence and reviewed narration settings."""

import hashlib
import json
import re

import streamlit as st

from course_kit._atomic import write_text_atomic
from course_kit.narration.tts import LEXICON_FILE, SETTINGS_FILE, Lexicon


def baseline_frame(prior, current):
    """Match stable cue/phase IDs even after the author inserts or reorders cues."""
    for sample, filename in zip(prior.get("samples", []), prior["frames"], strict=False):
        if (sample["cue"], sample["phase"]) == (current["cue"], current["phase"]) and re.fullmatch(
            r"[a-f0-9]{64}\.png", filename
        ):
            return filename
    return None


def evidence(root, lesson):
    folder = root / "build/quality" / lesson.part_id / lesson.chapter_id
    with st.expander("Quality review"):
        st.code(f"course-kit quality --part {lesson.part_id} --chapter {lesson.chapter_id}", language="bash")
        if not (folder / "report.json").exists():
            return
        report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
        if report["findings"]:
            st.dataframe(report["findings"], hide_index=True)
        else:
            st.success("No deterministic findings in the last report.")
        frames = report["frames"]
        if not frames:
            return
        choices = [f"{f['cue']} · {f['phase']} · {f['seconds']} s" for f in frames]
        index = choices.index(st.selectbox("Evidence frame", choices))
        logs = sorted(folder.glob("review-*.json"))
        columns = st.columns(2 if logs else 1)
        if logs:
            prior = json.loads(logs[0].read_text(encoding="utf-8"))
            previous = baseline_frame(prior, frames[index])
            if previous and (folder / previous).is_file():
                columns[0].image(str(folder / previous), caption="First review")
            else:
                columns[0].caption("No matching baseline for this cue and phase.")
        if re.fullmatch(r"[0-9]+-(start|motion|end)\.png", frames[index]["file"]):
            columns[-1].image(str(folder / frames[index]["file"]), caption="Latest check")
        for log in logs:
            record = json.loads(log.read_text(encoding="utf-8"))
            st.text(record.get("advice", record["status"]))


def voice(root, lesson, editable):
    settings = root / SETTINGS_FILE
    if not settings.is_file():
        return
    with st.expander("Voice and pronunciation"):
        original = settings.read_text(encoding="utf-8")
        config = json.loads(original)
        if not editable:
            st.caption(f"{config['voice']['name']} · speed {config['speech']['speed']}")
            return
        key = hashlib.sha256((str(root) + original + lesson.chapter_id).encode()).hexdigest()[:12]
        mode = st.radio("Change", ["Voice and speed", "Pronunciation"], horizontal=True)
        if mode == "Voice and speed":
            st.caption("A voice change affects every synthesized cue. Use the checksum of the new voice file.")
            voice = config["voice"]
            name = st.text_input("Voice name", voice["name"], key="voice_" + key)
            sha = st.text_input("Voice SHA-256", voice["sha256"], key="checksum_" + key)
            if not re.fullmatch("[A-Za-z0-9_-]+", name) or not re.fullmatch("[a-f0-9]{64}", sha):
                st.warning("Check the voice name and SHA-256.")
                return
            if name != voice["name"] and sha == voice["sha256"]:
                st.warning("Update the voice checksum.")
                return
            voice.update(name=name, sha256=sha)
            config["speech"]["speed"] = st.number_input(
                "Speech speed", 0.5, 2.0, float(config["speech"]["speed"]), 0.05
            )
        else:
            settings = root / LEXICON_FILE
            original = settings.read_text(encoding="utf-8") if settings.exists() else "{}"
            config = json.loads(original)
            cue = st.selectbox("Pronunciation cue", [c.cue for c in lesson.narration])
            match = st.text_input("Written term", key="term_" + key + cue)
            say = st.text_input("Speak as", key="say_" + key + cue)
            if not match.strip() or not say.strip():
                return
            key = f"{lesson.part_id}/{lesson.chapter_id}/{cue}"
            rules = config.setdefault("cues", {}).setdefault(key, [])
            rules[:] = [r for r in rules if r["match"] != match]
            rules.append(dict(match=match, say=say))
            Lexicon.from_dict(config)
        if config == json.loads(original):
            return
        new = json.dumps(config, indent=2, ensure_ascii=False) + "\n"
        digest = hashlib.sha256((str(settings) + original + new).encode()).hexdigest()[:12]
        st.code(new, language="json")
        if st.button(f"Apply speech settings · {digest}", key=f"speech_{digest}"):
            from course_kit.orchestration import active_job

            if active_job(str(root)) or not settings.resolve().is_relative_to(root.resolve()):
                st.warning("Check the file path and running jobs.")
                return
            write_text_atomic(settings, new)
            st.rerun()
