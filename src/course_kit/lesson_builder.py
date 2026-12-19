"""Reviewed short lessons. Models supply text only. The scene and player are trusted templates."""

import hashlib
import json
import os
import tempfile
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from pathlib import Path
from urllib.parse import urlsplit

from course_kit.storyboard import DEFAULT_STYLE
from course_kit.validate import validate_course

OLLAMA = "http://127.0.0.1:11434/v1/chat/completions"
FIELDS = ("title", "goal", "question", "answer", "alternative", "feedback")
SCENE = """from textwrap import fill

from manim import LEFT, FadeIn, FadeOut, Line, Text
from course_kit.video.scene import NarratedScene
from course_kit.narration.tts import cue_audio_info


class GuidedLesson(NarratedScene):
    chapter_id = "S01"

    def construct(self):
        total = len(self.chapter.narration)
        for index, segment in enumerate(self.chapter.narration, 1):
            audio = cue_audio_info(self.chapter, segment.cue)
            spoken = audio.get("duration_s") or segment.words / 2.15 + .6
            with self.cue(segment.cue):
                width = 5.85 if self.story_art else 11.6
                label = Text(fill(segment.text, 27 if self.story_art else 40), font="DejaVu Sans",
                             font_size=35, line_spacing=1.15).set_color("#E8EDF3")
                label.scale(min(1, width / max(label.width, .01), 4.25 / max(label.height, .01)))
                label.move_to([0, .1, 0]).to_edge(LEFT, buff=.82)
                heading = Text(self.chapter.title, font="DejaVu Sans", font_size=23).set_color("#68D9C3")
                heading.scale(min(1, width / max(heading.width, .01)))
                heading.move_to([0, 3.08, 0]).to_edge(LEFT, buff=.82)
                progress = Line([-6.29, 2.64, 0], [-6.29 + width * index / total, 2.64, 0],
                                stroke_width=4, color="#68D9C3")
                self.add(heading, progress)
                self.play(FadeIn(label), run_time=.35)
                self.wait(max(float(segment.beat), spoken - .6))
                self.play(FadeOut(label), run_time=.25)
                self.remove(heading, progress)
"""
PLAYER = """import streamlit as st
from course_kit.ui.app import run


def activity(activity_id):
    st.text_area("Write your reasoning", key="notes_" + activity_id)


run(activity)
"""


def chat_mode():
    """Limit guided authoring only. No fallback to a different provider."""
    mode = os.getenv("COURSE_KIT_CHAT_MODE", "standard").strip().lower()
    if mode not in ("manual", "local", "standard"):
        raise ValueError("Choose manual, local or standard for COURSE_KIT_CHAT_MODE.")
    return mode


def probe_chat(model, endpoint=OLLAMA, *, remote=False):
    """Check plain text with a fixed prompt. Never send the lesson or run returned code."""
    answer = request_text("Reply with only the word READY.", model, endpoint, remote=remote)
    if answer.casefold() != "ready":
        raise ValueError("The server responded but did not follow the text check. Review the model choice.")
    return "Plain text check passed. Code, images and factual accuracy were not tested."


def local_models():
    """Ask the local Ollama server which models are already present, without pulling one."""
    if chat_mode() == "manual":
        raise ValueError("Manual mode disables model connections.")
    conn = HTTPConnection("127.0.0.1", 11434, timeout=4)
    try:
        conn.request("GET", "/api/tags")
        reply = conn.getresponse()
        if reply.status != 200:
            raise ValueError("Ollama could not list its downloaded models.")
        models = json.loads(reply.read(1 << 20))["models"]
        return {
            row["name"]: int(row["size"])
            for row in models
            if isinstance(row["name"], str) and not row.get("remote_model") and not row.get("remote_host")
        }
    except (HTTPException, OSError, KeyError, TypeError, json.JSONDecodeError) as err:
        raise ValueError("Open Ollama, then check for downloaded models again.") from err
    finally:
        conn.close()


def request_text(prompt, model, endpoint=OLLAMA, *, remote=False, schema=None):
    """Loopback by default. No automatic proxying, redirects, provider retries or fallback."""
    url = urlsplit(endpoint)
    if (
        url.username is not None
        or url.password is not None
        or url.query
        or url.fragment
        or not url.hostname
        or not model.strip()
        or len(prompt) > 32000
    ):
        raise ValueError("Check endpoint and model. Keep the request under 32,000 characters.")
    local = url.hostname in ("127.0.0.1", "::1")
    mode = chat_mode()
    if mode == "manual" or (mode == "local" and not local):
        raise ValueError("The selected endpoint is disabled by COURSE_KIT_CHAT_MODE.")
    if local and url.scheme == "http":
        conn = HTTPConnection(url.hostname, url.port, timeout=120)
    elif not local and remote and url.scheme == "https":
        conn = HTTPSConnection(url.hostname, url.port, timeout=120)
    else:
        raise ValueError("Use loopback HTTP for local models or explicitly approve a remote HTTPS request.")
    headers = {"Content-Type": "application/json"}
    if not local and (key := os.getenv("COURSE_KIT_AUTHOR_KEY")):
        if os.getenv("COURSE_KIT_AUTHOR_ENDPOINT") != endpoint:
            raise ValueError("Set COURSE_KIT_AUTHOR_ENDPOINT to the exact trusted URL for your key.")
        headers["Authorization"] = "Bearer " + key
    payload = {"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0, "max_tokens": 900}
    if schema:
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "lesson", "strict": True, "schema": schema},
        }
    try:
        conn.request("POST", url.path or "/", json.dumps(payload), headers)
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"Model returned HTTP {response.status}. Check the model name and access.")
        data = json.loads(response.read(128 * 1024))
        text = data["choices"][0]["message"]["content"]
        if not isinstance(text, str) or not text.strip():
            raise ValueError("The model returned no text.")
        return text.strip()
    except (HTTPException, OSError, KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError("No usable response. Check that the selected chat server is running.") from exc
    finally:
        conn.close()


def suggest(notes, model, endpoint=OLLAMA, *, remote=False):
    raw = request_text(
        "Write a short lesson outline in 3 plain sentences, one per line. "
        "Explain the concept, give a concrete example and finish with a practice prompt. "
        "Use only these teaching notes. Do not output code.\n" + notes,
        model,
        endpoint,
        remote=remote,
    )
    return [s.strip() for s in raw.splitlines() if s.strip()][:12]


def check(draft):
    if not isinstance(draft, dict) or any(not isinstance(draft.get(k), str) or not draft[k].strip() for k in FIELDS):
        raise ValueError("Complete the lesson and both answer choices.")
    if draft["answer"].strip().casefold() == draft["alternative"].strip().casefold():
        raise ValueError("Give two different answers.")
    cues = draft.get("cues")
    if not isinstance(cues, list) or not 1 <= len(cues) <= 12:
        raise ValueError("Include between 1 and 12 scenes.")
    for cue in cues:
        if (
            not isinstance(cue, dict)
            or not isinstance(cue.get("text"), str)
            or not 1 <= len(cue["text"].strip()) <= 300
        ):
            raise ValueError("Each scene needs 1–300 characters of narration.")
        if type(cue.get("pause")) not in (int, float) or not 0.3 <= cue["pause"] <= 12:
            raise ValueError("Use a minimum hold between 0.3 and 12 seconds.")


def create(draft, parent, art=None):
    """Create a fresh course. Never replace another course or a hand-written scene."""
    from jinja2 import Template

    check(draft)
    base = Path(__file__).resolve().parent
    template = base / "_template/template"
    if not template.exists():
        template = base.parents[1] / "template"
    settings = Template((template / "content/narration_tts.json.jinja").read_text(encoding="utf-8")).render(
        language="en"
    )
    parent = Path(parent)
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as work:
        root = Path(work) / "course"

        def write(path, obj):
            dest = root / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        title = draft["title"]
        token = hashlib.sha256(os.urandom(16)).hexdigest()[:12]
        write(
            "content/course.json",
            dict(
                course_id="lesson-" + token,
                title=title,
                parts={"part01": title},
                narration_preview={"part": "part01", "cues": ["S01/c01"]},
            ),
        )
        write("content/narration_tts.json", json.loads(settings))
        write("content/pronunciation.json", {"rules": [], "cues": {}})
        options = sorted([draft["alternative"], draft["answer"]], key=str.casefold)
        question = dict(question=draft["question"], options=options)
        reflection = dict(question, correct=options.index(draft["answer"]), explanation=draft["feedback"])
        ch = dict(
            id="S01",
            title=title,
            scene_class="GuidedLesson",
            activity_id="A01",
            objective=draft["goal"],
            target_duration_s=sum(max(len(c["text"].split()) / 2.15 + 0.6, c["pause"] + 0.6) for c in draft["cues"]),
            prediction=dict(question, feedback="Keep your prediction and revisit it after the lesson."),
            reflection=reflection,
        )
        write(
            "content/part01/lesson.json",
            dict(
                part_id="part01",
                title=title,
                short_title=title,
                teaching_sequence=["predict", "watch", "explore", "reflect"],
                learning_outcomes=[draft["goal"]],
                glossary={title: draft["goal"]},
                next_preview="Explain the idea in your own words.",
                chapters=[ch],
                activities={"A01": dict(title="Try it", try_this=[draft["question"]], teacher_notes=draft["feedback"])},
                knowledge_check=dict(questions=[reflection], closing_prompt="I predicted ___ because ___. "),
            ),
        )
        segments = []
        board = []
        for i, c in enumerate(draft["cues"], 1):
            key = f"c{i:02}"
            segments.append(dict(cue=key, beat=str(c["pause"]), text=c["text"]))
            layers = []
            if art and c.get("illustrate"):
                from course_kit.art_library import install

                layers = [install(root, art)]
            board.append(dict(cue=key, mode="hybrid" if layers else "native", data_source=None, layers=layers))
        write("content/part01/narration/S01.json", dict(chapter_id="S01", segments=segments))
        write("content/visual_style.json", DEFAULT_STYLE)
        write("content/part01/storyboards/S01.json", dict(version=1, chapter_id="S01", cues=board))
        (root / "animations").mkdir()
        (root / "animations/part01.py").write_text(SCENE, encoding="utf-8")
        (root / "streamlit_app.py").write_text(PLAYER, encoding="utf-8")
        if errors := validate_course(root):
            raise ValueError("\n".join(errors))
        destination = parent / ("lesson-" + token)
        root.rename(destination)
        return destination


def command(args):
    if args.action == "probe":
        print(probe_chat(args.model, args.endpoint, remote=args.allow_remote))
        return 0
    if args.input is None:
        raise ValueError("Choose an input file for outline or create.")
    if args.action == "outline":
        notes = args.input.read_text(encoding="utf-8")
        print("\n".join(suggest(notes, args.model, args.endpoint, remote=args.allow_remote)))
    else:
        print(create(json.loads(args.input.read_text(encoding="utf-8")), args.output))
    return 0


def add_parsers(sub):
    p = sub.add_parser("lesson", help="Draft an outline from text or build a reviewed JSON lesson")
    p.add_argument("action", choices=("outline", "create", "probe"))
    p.add_argument("input", type=Path, nargs="?")
    p.add_argument("--model", default="")
    p.add_argument("--endpoint", default=OLLAMA)
    p.add_argument("--allow-remote", action="store_true")
    p.add_argument("--output", type=Path, default=Path.home() / "Course Kit")
    p.set_defaults(func=command)
