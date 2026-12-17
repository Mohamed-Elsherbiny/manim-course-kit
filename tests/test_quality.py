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
