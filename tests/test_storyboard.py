import json
from copy import deepcopy

import pytest
from test_authoring import _course

from course_kit import storyboard as sb
from course_kit.cli import main
from course_kit.registry import load_part
from course_kit.validate import validate_course

LAYER = dict(
    id="title",
    provider="canva",
    asset="opener",
    size=[596, 336],
    slot="stage",
    anchor="center",
    motion="fade",
    fallback="native",
)


def hybrid(ch):
    board = sb.template(ch)
    board["cues"][0].update(mode="hybrid", layers=[deepcopy(LAYER)])
    return board


def test_optional_storyboard(tmp_path, monkeypatch, capsys):
    root = _course(tmp_path)
    monkeypatch.setenv("COURSE_ROOT", str(root))
    chapter = load_part("demo", root).chapter("D01")
    assert sb.load_storyboard(root, chapter) is None
    assert validate_course(root) == []
    args = ["--part", "demo", "--chapter", "D01"]
    assert main(["storyboard", "init", *args]) == 0
    assert chapter.narration[0].text in capsys.readouterr().out
    path = root / sb.board_path(chapter)
    board = hybrid(chapter)
    path.write_text(json.dumps(board))
    assert main(["storyboard", "init", *args]) == 0
    assert json.loads(path.read_text()) == board
    assert not validate_course(root)
    board["cues"].pop()
    path.write_text(json.dumps(board))
    assert main(["storyboard", "check", *args]) == 1
    assert any("cue IDs" in msg for msg in validate_course(root))


@pytest.mark.parametrize(
    "mutate",
    [
        lambda s, b: s.update(canvas=[1080, 1920]),
        lambda s, b: s["palette"].update(text="red"),
        lambda s, b: s["typography"].update(title=True),
        lambda s, b: s.update(captions=[0, 800, 1920, 200]),
        lambda s, b: s["layout"].update(right=[1900, 10, 100, 100]),
        lambda s, b: b.update(version=2),
        lambda s, b: b["cues"].reverse(),
        lambda s, b: b["cues"][0].update(cue="c02"),
        lambda s, b: b["cues"][0].update(data_source="bad"),
        lambda s, b: b["cues"][0].update(mode="native"),
        lambda s, b: b["cues"][0]["layers"].append(LAYER),
        lambda s, b: b["cues"][0]["layers"][0].update(asset="../file"),
        lambda s, b: b["cues"][0]["layers"][0].update(size=[-1, 200]),
        lambda s, b: b["cues"][0]["layers"][0].update(slot="unknown"),
        lambda s, b: b["cues"][0]["layers"][0].update(fallback="ignore"),
    ],
)
def test_invalid_visual_specs(course_root, mutate):
    chapter = load_part("demo").chapter("D01")
    style, board = deepcopy(sb.DEFAULT_STYLE), hybrid(chapter)
    mutate(style, board)
    with pytest.raises(ValueError):
        sb.validate_board(board, style, chapter)


def test_placement_and_fallback_appearance(course_root):
    from PIL import Image

    from course_kit.authoring.artifacts import render_inputs_changed
    from course_kit.video.inputs import render_inputs

    chapter = load_part("demo").chapter("D01")
    board = hybrid(chapter)
    layer = board["cues"][0]["layers"][0]
    layer.update(slot="right", anchor="left", provider="local")
    w, h, (x, y, _) = sb.placement(sb.DEFAULT_STYLE, layer, 16, 9)
    assert w / h == pytest.approx(596 / 336)
    assert x - w / 2 == pytest.approx(984 / 120 - 8)
    assert y - h / 2 > 4.5 - 930 / 120
    timing = {"inputs": render_inputs(course_root, [])}
    files = []
    sb.write_text_atomic(course_root / sb.STYLE, json.dumps(sb.DEFAULT_STYLE))
    sb.write_text_atomic(course_root / sb.board_path(chapter), json.dumps(board))
    assert render_inputs_changed(chapter, timing)
    assert sb.load_storyboard(course_root, chapter, files.append).assets["c01", "title"] is None
    timing["inputs"] = render_inputs(course_root, [], files)
    assert render_inputs_changed(chapter, timing) == []
    png = course_root / "assets/visuals/local/opener.png"
    png.parent.mkdir(parents=True)
    Image.new("RGB", (596, 336), "navy").save(png)
    assert render_inputs_changed(chapter, timing) == ["assets/visuals/local/opener.png"]


def test_studio_review(tmp_path, monkeypatch):
    from test_studio import _click, _enable_editing, _studio

    root = _course(tmp_path)
    chapter = load_part("demo", root).chapter("D01")
    sb.write_text_atomic(root / sb.STYLE, json.dumps(sb.DEFAULT_STYLE))
    sb.write_text_atomic(root / sb.board_path(chapter), json.dumps(hybrid(chapter)))
    app = _studio(monkeypatch, root, edit=True)
    assert not any(b.key.startswith("approve_story_") for b in app.button)
    _enable_editing(app)
    key = next(b.key for b in app.button if b.key.startswith("approve_story_"))
    _click(app, key)
    assert any("Storyboard approved" in s.value for s in app.success)
    sb.write_text_atomic(root / sb.STYLE, json.dumps(sb.DEFAULT_STYLE, indent=2))
    app.run()
    assert any(b.key.startswith("approve_story_") and b.key != key for b in app.button)


def test_local_svg(course_root):
    chapter = load_part("demo").chapter("D01")
    board = hybrid(chapter)
    layer = board["cues"][0]["layers"][0]
    layer.update(format="svg", provider="local", size=[100, 100])
    sb.write_text_atomic(course_root / sb.STYLE, json.dumps(sb.DEFAULT_STYLE))
    sb.write_text_atomic(course_root / sb.board_path(chapter), json.dumps(board))
    svg = course_root / "assets/visuals/local/opener.svg"
    svg.parent.mkdir(parents=True)
    svg.write_text('<svg width="100" height="100"><circle cx="50" cy="50" r="44"/></svg>')
    assert sb.load_storyboard(course_root, chapter).assets["c01", "title"] == svg
    svg.write_text('<svg width="100" height="100"><image href="outside.png"/></svg>')
    with pytest.raises(ValueError, match="Unsupported SVG"):
        sb.load_storyboard(course_root, chapter)


def test_clip_schema(course_root):
    chapter = load_part("demo").chapter("D01")
    board = hybrid(chapter)
    layer = board["cues"][0]["layers"][0]
    layer.update(format="mp4", provider="local", duration=6, motion="still")
    sb.validate_board(board, sb.DEFAULT_STYLE, chapter)
    for value in [False, -1, 0, 601, "2"]:
        layer.update(duration=value)
        with pytest.raises(ValueError, match="duration"):
            sb.validate_board(board, sb.DEFAULT_STYLE, chapter)
