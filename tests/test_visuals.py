import json
from unittest.mock import Mock

import pytest
from PIL import Image

from course_kit.cli import main
from course_kit.video.inputs import changed_inputs, render_inputs
from course_kit.visuals import canva_png


def test_selective_rebuild_after_canva_import(course_root, tmp_path):
    source = tmp_path / "page.png"
    Image.new("RGB", (32, 18), "navy").save(source)

    def register(name):
        return main(["import-canva", name, str(source), "--design-id", "DEMO", "--page", "2", "--rights", "example"])

    def inputs(name):
        scene = Mock()
        path = canva_png(scene, name)
        manifest = json.loads((path.parent / "manifest.json").read_text())
        assert (manifest["page"], manifest["width"], manifest["height"]) == (2, 32, 18)
        return render_inputs(course_root, [], [call.args[0] for call in scene.record_input.call_args_list])

    assert register("a") == register("b") == 0
    a, b = inputs("a"), inputs("b")
    assert register("a") == 0
    assert not changed_inputs(course_root, a)
    source.write_bytes(b"bad")
    assert register("a") == 1
    assert not changed_inputs(course_root, a)
    Image.new("RGB", (32, 18), "orange").save(source)
    assert register("a") == 0
    assert changed_inputs(course_root, a) == ["assets/visuals/canva/a/manifest.json"]
    assert not changed_inputs(course_root, b)
    assert register("../outside") == 1
    canva_png(Mock(), "a").write_bytes(b"broken")
    with pytest.raises(ValueError, match="Damaged"):
        canva_png(Mock(), "a")
