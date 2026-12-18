"""Local learner evidence. Only explicitly public fields cross the player boundary."""

import json
from pathlib import Path

import streamlit as st

from .slides import _media_url


def evidence(ch, timing):
    path = ch.transcript_path.parents[1] / "checkpoints" / f"{ch.id}.json"
    public = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    ids = {c.cue for c in ch.narration}
    if not isinstance(public, dict) or public.keys() - ids:
        raise ValueError("Check checkpoint cue IDs")
    starts = {c["cue"]: c["start"] for c in timing.get("cues", [])}
    rows = []
    for cue in ch.narration:
        extra = public.get(cue.cue, {})
        if (
            not isinstance(extra, dict)
            or extra.keys() - {"prompt", "hint", "note", "parameters"}
            or any(not isinstance(v, str) for v in extra.values())
        ):
            raise ValueError("Expected public prompt, hint, note or parameters as text")
        rows.append(dict(start=starts.get(cue.cue), text=cue.text, **extra))
    return rows


def search(chapter, rows, query):
    needle = query.casefold().strip()
    for row in rows:
        words = " · ".join(row[k] for k in ("text", "note", "parameters") if row.get(k))
        if needle and needle in words.casefold():
            t = row["start"]
            stamp = f"{int(t) // 60:02d}:{int(t) % 60:02d}" if t is not None else "untimed"
            yield f"{chapter} · {stamp} — {words}"


def player(url, rows, captions):
    points = [
        dict(t=r["start"], prompt=r["prompt"], hint=r.get("hint", ""))
        for r in rows
        if r.get("prompt") and r["start"] is not None
    ]
    payload = json.dumps([url, points, captions]).replace("<", r"\u003c")
    return Path(__file__).with_name("prediction.html").read_text(encoding="utf-8").replace("__DATA__", payload)


def interactive(ch, timing):
    rows = evidence(ch, timing)
    if not any(r.get("prompt") and r["start"] is not None for r in rows):
        return False
    url = _media_url(ch.video_path, f"prediction.{ch.part_id}.{ch.id}")
    captions = ch.caption_path.read_text(encoding="utf-8") if ch.caption_path.is_file() else ""
    st.iframe(player(url, rows, captions), height="content")
    return True


def find_passage(ch, timing):
    query = st.text_input("Find evidence in this lesson", key=f"search_{ch.part_id}_{ch.id}")
    if query.strip():
        hits = list(search(ch.id, evidence(ch, timing), query))
        for hit in hits[:10]:
            st.text(hit)
        if not hits:
            st.caption("No matching passage in the learner material.")
