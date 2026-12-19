"""Teacher edition of the chapter videos: silent animated slides driven by the presenter.

The packaged chapter video is reused as-is. Its measured cue timings split it into one slide
per narration cue: entering a slide plays that cue's animation muted, then the player holds the
final frame until the teacher advances. The narration text becomes the speaker notes.
"""

from __future__ import annotations

import html
import json
from importlib import resources
from pathlib import Path

import streamlit as st

from course_kit.registry import ChapterSpec


def _beat_title(beat: str) -> str:
    words = beat.replace("_", " ").replace("-", " ").strip()
    return words[:1].upper() + words[1:]


def slide_deck(timing: dict) -> list[dict]:
    """One slide per narration cue with the video interval that animates it."""
    slides = []
    for cue in timing.get("cues", []):
        start, end = float(cue["start"]), float(cue["end"])
        if end > start:
            slides.append(
                {
                    "start": round(start, 3),
                    "end": round(end, 3),
                    "title": _beat_title(cue.get("beat") or cue["cue"]),
                    "notes": cue.get("text", ""),
                }
            )
    return slides


def _media_url(path: Path, coordinates: str) -> str:
    """Serve the video through Streamlit's media endpoint (with HTTP range support for seeking)."""
    from streamlit import config, runtime

    if not runtime.exists():
        return ""
    url = runtime.get_instance().media_file_mgr.add(str(path), "video/mp4", coordinates)
    base = (config.get_option("server.baseUrlPath") or "").strip("/")
    # srcdoc inherits the app document URL. Keep the unprefixed media route relative
    # so a reverse proxy mount (such as Community Cloud /~/+/) is not discarded.
    return f"/{base}{url}" if base else url.removeprefix("/")


def player_html(deck: dict) -> str:
    from .i18n import language, table

    texts = table()
    template = resources.files(__package__).joinpath("slide_player.html").read_text(encoding="utf-8")
    for key, text in texts.items():
        if key.startswith("sp_"):
            # The hint carries <kbd> markup; every other text is escaped for HTML text and attributes.
            template = template.replace(f"__T_{key}__", text if key == "sp_hint" else html.escape(text))
    template = template.replace("__LANG__", language())
    deck = {**deck, "t": {k: v for k, v in texts.items() if k.startswith("sp_")}}
    payload = json.dumps(deck).replace("</", "<\\/")
    return template.replace("__DECK__", payload)


def render_slides(ch: ChapterSpec, timing: dict) -> None:
    slides = slide_deck(timing)
    deck = {
        "url": _media_url(ch.video_path, f"teacher_slides.{ch.part_id}.{ch.id}"),
        "chapter": ch.id,
        "title": ch.title,
        "slides": slides,
    }
    st.iframe(player_html(deck), height="content")
