import pytest

from course_kit.quality import inspect


def test_layout_evidence():
    text = dict(box=[-0.1, 0.85, 0.7, 0.95], size=12, color="#111111")
    sample = dict(time=1.5, objects=[text, text], captions=[0, 0.86, 1, 1], background="#000000")
    cue = dict(cue="c01", start=1, end=2, text="four words per second", audio_duration_s=1.3, layout=[sample, sample])
    timing = {"cues": [cue]}
    issues = inspect(timing, {"c01/overlap/0,1": "Intentional crossfade"})
    assert {i["issue"] for i in issues} == {
        "clipping",
        "pace",
        "speech",
        "overlap",
        "captions",
        "small_type",
        "contrast",
    }
    waived = [i for i in issues if i["exception"]]
    assert len(waived) == 1 and waived[0]["seconds"] == 1.5
    with pytest.raises(ValueError):
        inspect(timing, {"c01/overlap/0,1": ""})
    cue.pop("layout")
    assert "unmeasured" in [i["issue"] for i in inspect(timing)]


def test_review_limits_and_presets(course_root, monkeypatch):
    import json
    from unittest.mock import Mock

    from course_kit.factory import teaching
    from course_kit.registry import load_part

    chapter = load_part("demo").chapter("D01")

    def audit(root, chapter):
        path = root / "build/quality/demo/D01/frame.png"
        path.write_bytes(b"fixture")
        return {"frames": [{"file": "frame.png"}], "findings": [{"issue": "clipping"}]}

    monkeypatch.setattr(teaching, "audit", audit)
    client = Mock()
    monkeypatch.setattr(teaching, "HTTPConnection", client)
    monkeypatch.setattr(teaching, "HTTPSConnection", client)
    response = client.return_value.getresponse.return_value
    response.status = 200
    response.read.return_value = json.dumps(
        {"choices": [{"message": {"content": "Check the 3 m label against 2 m."}}], "usage": {"total_tokens": 25}}
    )
    a = teaching.review(course_root, chapter, "local", "vision")
    assert json.loads(a.read_text())["usage"]["total_tokens"] == 25
    args = (course_root, chapter, "compatible", "vision", "https://example.org/v1/chat/completions")
    with pytest.raises(ValueError):
        teaching.review(*args, rounds=2, ceiling=10, budget=5)
    b = teaching.review(*args, rounds=2, ceiling=10, budget=10)
    assert "3 m" in json.loads(b.read_text())["advice"]
    response.status = 403
    with pytest.raises(teaching.StepFailed):
        teaching.review(*args, rounds=3, ceiling=10, budget=20)
    assert json.loads((b.parent / "review-3.json").read_text())["status"] == "failed"


def test_voice_change(tmp_path, monkeypatch):
    import json

    from test_authoring import _course
    from test_studio import _click, _enable_editing, _studio

    root = _course(tmp_path)
    app = _enable_editing(_studio(monkeypatch, root, edit=True))
    next(n for n in app.number_input if n.label == "Speech speed").set_value(1.1).run()
    _click(app, next(b.key for b in app.button if (b.key or "").startswith("speech_")))
    assert json.loads((root / "content/narration_tts.json").read_text())["speech"]["speed"] == 1.1


def test_review_alignment():
    from course_kit.studio.inspection import baseline_frame

    images = ["a" * 64 + ".png", "b" * 64 + ".png"]
    first = dict(cue="c01", phase="start")
    second = dict(cue="c02", phase="motion")
    prior = dict(samples=[first, second], frames=images)
    assert baseline_frame(prior, second) == images[1]
    assert baseline_frame(prior, dict(cue="new", phase="start")) is None
    assert baseline_frame({"frames": images}, first) is None


def test_caption_boundary_matches_storyboard():
    from course_kit.quality import caption_bounds, geometry
    from course_kit.storyboard import DEFAULT_STYLE

    text = dict(box=[0.1, 0.8, 0.4, 930.5 / 1080], size=20, color="#ffffff")
    assert caption_bounds() == caption_bounds(DEFAULT_STYLE) == [0, 930 / 1080, 1, 1]
    assert list(geometry([text], "#000000")) == [("captions", "0")]
    text["box"][3] = 930 / 1080
    assert not list(geometry([text], "#000000"))
    assert caption_bounds({"canvas": [100, 200], "captions": [5, 150, 90, 40]}) == [0.05, 0.75, 0.95, 0.95]
