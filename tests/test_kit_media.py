"""Caption, slide-deck and narration-preview checks (no Manim or PyAV needed)."""

from __future__ import annotations

import re

from course_kit.narrate_cli import preview_cues
from course_kit.ui.slides import player_html, slide_deck
from course_kit.video.package import build_vtt

VTT_TIME = re.compile(r"(\d\d):(\d\d):(\d\d)\.(\d\d\d) --> (\d\d):(\d\d):(\d\d)\.(\d\d\d)")


def _secs(h, m, s, ms):
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def test_captions_follow_cue_timing_and_keep_every_word():
    long = " ".join(f"word{i}" for i in range(40))
    cues = [{"start": 0.5, "end": 6.0, "text": long}, {"start": 6.0, "end": 8.0, "text": "Short closing cue."}]
    vtt = build_vtt(cues)
    assert vtt.startswith("WEBVTT")
    times = [(_secs(*m.groups()[:4]), _secs(*m.groups()[4:])) for m in VTT_TIME.finditer(vtt)]
    assert len(times) > 2 and times[0][0] == 0.5
    assert all(a < b <= c + 1e-3 for (a, b), (c, _) in zip(times, times[1:], strict=False))
    assert times[-1][1] <= 8.0
    body = [ln for ln in vtt.splitlines() if ln and not VTT_TIME.match(ln) and not ln.isdigit() and ln != "WEBVTT"]
    assert " ".join(body).split() == (long + " Short closing cue.").split()
    assert all(len(ln) <= 48 for ln in body)


def test_slide_deck_follows_cues_and_notes_cannot_close_the_script():
    timing = {
        "cues": [
            {"cue": "c01", "beat": "three_questions", "start": 0.0, "end": 7.4, "text": "Intro </script> text"},
            {"cue": "c02", "beat": "", "start": 7.4, "end": 7.4, "text": "empty interval"},
            {"cue": "c03", "beat": "four_item_checklist", "start": 7.4, "end": 12.0, "text": "Last"},
        ]
    }
    slides = slide_deck(timing)
    assert [(s["title"], s["start"], s["end"]) for s in slides] == [
        ("Three questions", 0.0, 7.4),
        ("Four item checklist", 7.4, 12.0),
    ]
    html = player_html({"url": "", "chapter": "S00", "title": "T", "slides": slides})
    assert html.count("</script>") == 1


def test_preview_uses_configured_cues_or_the_first_four(course_root):
    assert preview_cues("demo") == ["D01/c01", "D02/c02"]
    path = course_root / "content" / "course.json"
    path.write_text(path.read_text(encoding="utf-8").replace('"part": "demo"', '"part": "other"'), encoding="utf-8")
    from course_kit.registry import cache_clear

    cache_clear()
    assert preview_cues("demo") == ["D01/c01", "D01/c02", "D02/c01", "D02/c02"]
