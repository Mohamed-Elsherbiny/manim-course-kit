import json
from types import SimpleNamespace

import pytest

from course_kit.ui.learning import evidence, player, search


def test_public_only(tmp_path):
    ch = SimpleNamespace(
        transcript_path=tmp_path / "narration" / "A.md",
        id="A",
        narration=[SimpleNamespace(cue="x", text="Update")],
        solution="secret",
    )
    path = tmp_path / "checkpoints" / "A.json"
    assert not list(search("A", evidence(ch, {}), "secret"))
    path.parent.mkdir()
    path.write_text(json.dumps({"x": {"prompt": "</script>", "hint": "hint", "note": "variance", "parameters": "R=4"}}))
    rows = evidence(ch, {"cues": [{"cue": "x", "start": 65.1}]})
    assert list(search("A", rows, "Variance")) == ["A · 01:05 — Update · variance · R=4"]
    html = player("", rows, "")
    assert html.count("</script>") == 1 and "variance" not in html
    path.write_text('{"x":{"solution":"secret"}}')
    with pytest.raises(ValueError):
        evidence(ch, {})


def test_metrics():
    from course_kit.classroom.assessment import scientific

    for metric in ("rmse", "innovation"):
        for value in (0, 1, 2):
            assert scientific(metric, [value], 1, lambda: [0]) == (value, value <= 1)
    assert scientific("stability", [[1]], 1) == (1, False)
    assert scientific("stability", [[0.9]], 1)[1]
    assert scientific("covariance", [[1, 0], [0, 0]], 0)[1]
    assert not scientific("covariance", [[1, 2], [2, 1]], 0)[1]
    with pytest.raises(ValueError):
        scientific("covariance", [[float("nan")]], 0)


def test_cohort(tmp_path):
    from course_kit.classroom.assessment import summary
    from course_kit.classroom.service import Classroom, Database, Identity

    db = Database(tmp_path / "data.db")
    db.migrate()
    t, a, b = (Identity("iss", i) for i in "tab")
    room = Classroom(db, "A", frozenset({t}), {a: "east", b: "west"})
    with db.transaction() as conn:
        for course in ["A", "B"]:
            for student in "ab":
                conn.execute(
                    "INSERT INTO kit_work VALUES (?,?,?,?,?,?,?,?)",
                    (course, "iss", student, "w", "i", "v", "text", "now"),
                )
    room.save_progress(a, "01", True)
    Classroom(db, "B").save_progress(a, "02", True)
    room.add_feedback(t, a, "w", "retry", "#bias")
    room.add_feedback(t, a, "w", "ok", "#scale #scale")
    assert len(room.feedback(a)[a, "w"]) == 2
    assert summary(room, t) == [
        {"cohort": "east", "attempts": 1, "pending": 0, "completed chapters": 1, "#scale": 1},
        {"cohort": "west", "attempts": 1, "pending": 1, "completed chapters": 0, "#scale": 0},
    ]
    with pytest.raises(PermissionError):
        summary(room, a)


def test_keyboard_player():
    import os
    from pathlib import Path

    if not os.getenv("KIT_BROWSER_VIDEO"):
        pytest.skip("Set KIT_BROWSER_VIDEO to a local MP4 lasting at least two seconds")
    from playwright.sync_api import sync_playwright

    video = Path(os.environ["KIT_BROWSER_VIDEO"]).resolve().as_uri()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("KIT_BROWSER_CHANNEL"))
        page = browser.new_page(offline=True)
        page.set_default_timeout(6000)
        import tempfile

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "index.html"
            path.write_text(
                player(
                    video,
                    [dict(start=0.6, prompt="Predict", hint="Gain")],
                    "WEBVTT\n\n00:00:00.000 --> 00:00:03.000\nHello\n",
                ),
                encoding="utf-8",
            )
            page.goto(path.as_uri())
            page.evaluate("video.play()")
            page.wait_for_selector("button:focus")
            page.keyboard.press("Shift+Tab")
            page.keyboard.press("Enter")
            page.wait_for_selector("details[open]")
            page.keyboard.press("Tab")
            page.keyboard.press("Enter")
            page.wait_for_function("video.currentTime>1 && panel.hidden")
            assert page.evaluate("video.textTracks[0].cues.length") == 1
            page.evaluate("video.currentTime=0")
            page.wait_for_selector("button:focus")
            browser.close()
