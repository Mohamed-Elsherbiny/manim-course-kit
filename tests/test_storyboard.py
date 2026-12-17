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
