import json
from copy import deepcopy
from types import SimpleNamespace

import pytest
from test_authoring import _chapter, _course, _media

from course_kit import benchmark
from course_kit.video.inputs import render_inputs


def test_benchmark(tmp_path, monkeypatch):
    root = _course(tmp_path)
    _media(root)
    chapter = _chapter(root, "D01")
    monkeypatch.setattr(benchmark, "load_part", lambda *a: SimpleNamespace(chapters=[chapter]))
    timing = json.loads(chapter.timing_path.read_text(encoding="utf-8"))
    timing.update(pixel_width=854, pixel_height=480, frame_rate=15, inputs=render_inputs(root, []), scene_seconds=4.5)
    chapter.timing_path.write_text(json.dumps(timing), encoding="utf-8")
    initial = benchmark.snapshot(root)
    candidate = deepcopy(initial)
    row = candidate["chapters"]["demo/D01"]
    row.update(scene_seconds=5.0, layer_uses=3, unique_files=2)
    result = benchmark.compare(initial, candidate)["demo/D01"]
    assert result["scene_seconds_delta"] == 0.5 and result["repeated_uses"] == 1
    row["experiments"] = {"demo": "different"}
    with pytest.raises(ValueError, match="experiments changed"):
        benchmark.compare(initial, candidate)
    chapter.video_path.unlink()
    with pytest.raises(ValueError, match="current media"):
        benchmark.compare(initial, benchmark.snapshot(root))
    chapter.caption_path.write_text("invalid")
    with pytest.raises(ValueError, match="WebVTT"):
        benchmark.snapshot(root)
