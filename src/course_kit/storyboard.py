"""Versioned, optional visual directions keyed to the existing narration script."""

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

from course_kit._atomic import write_text_atomic
from course_kit.registry import ChapterSpec, load_part, project_root

STYLE = "content/visual_style.json"
DEFAULT_STYLE = {
    "version": 1,
    "canvas": [1920, 1080],
    "palette": {"background": "#101722", "text": "#E8EDF3", "accent": "#56B4E9", "secondary": "#E69F00"},
    "typography": {"family": "DejaVu Sans", "title": 44, "body": 30},
    "captions": [0, 930, 1920, 150],
    "layout": {"stage": [48, 36, 1824, 876], "left": [48, 36, 888, 876], "right": [984, 36, 888, 876]},
}


def board_path(ch):
    return Path("content") / ch.part_id / "storyboards" / f"{ch.id}.json"


def template(ch):
    return {
        "version": 1,
        "chapter_id": ch.id,
        "cues": [{"cue": c.cue, "mode": "native", "data_source": None, "layers": []} for c in ch.narration],
    }


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _fields(value, keys, where):
    _require(isinstance(value, dict) and set(value) == set(keys.split()), f"{where} requires exactly {keys}")


def _integers(value, count):
    return isinstance(value, list) and len(value) == count and all(type(n) is int for n in value)


def _version(data):
    _require(type(data["version"]) is int and data["version"] == 1, "Unsupported visual schema version")


def _name(value):
    return isinstance(value, str) and re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,80}", value)


def validate_style(style):
    _fields(style, "version canvas palette typography captions layout", "visual style")
    _version(style)
    canvas = style["canvas"]
    _require(_integers(canvas, 2) and min(canvas) > 0 and canvas[0] * 9 == canvas[1] * 16, "Expected a 16:9 canvas")
    palette = style["palette"]
    _require(isinstance(palette, dict) and {"background", "text", "accent"} <= palette.keys(), "Missing palette roles")
    for role, color in palette.items():
        _require(
            _name(role) and isinstance(color, str) and re.fullmatch("#[0-9a-fA-F]{6}", color), f"Invalid color {role}"
        )
    font = style["typography"]
    _fields(font, "family title body", "typography")
    _require(isinstance(font["family"], str) and font["family"].strip(), "Missing font family")
    _require(_integers([font["title"], font["body"]], 2) and font["title"] >= font["body"] > 0, "Invalid type sizes")
    layout = style["layout"]
    _require(isinstance(layout, dict) and "stage" in layout, "Layout needs a stage")
    for name, rect in [("captions", style["captions"]), *layout.items()]:
        _require(_name(name) and _integers(rect, 4), f"Invalid rectangle {name}")
        x, y, w, h = rect
        _require(
            min(x, y) >= 0 and min(w, h) > 0 and x + w <= canvas[0] and y + h <= canvas[1], f"{name} outside canvas"
        )
    cx, cy, cw, ch = style["captions"]
    for name, (x, y, w, h) in layout.items():
        _require(x + w <= cx or cx + cw <= x or y + h <= cy or cy + ch <= y, f"{name} overlaps captions")


@dataclass(frozen=True)
class Storyboard:
    style: dict
    cues: dict[str, dict]
    assets: dict[tuple[str, str], Path | None]


def validate_board(data, style, chapter: ChapterSpec):
    validate_style(style)
    _fields(data, "version chapter_id cues", "storyboard")
    _version(data)
    _require(data["chapter_id"] == chapter.id, "Wrong chapter_id")
    cues = data["cues"]
    _require(isinstance(cues, list), "Expected a cues list")
    expected = [c.cue for c in chapter.narration]
    actual = [c.get("cue") if isinstance(c, dict) else None for c in cues]
    _require(
        expected
        and all(isinstance(key, str) and key.strip() for key in expected)
        and actual == expected
        and len(set(expected)) == len(expected),
        f"Expected cue IDs in order: {expected}",
    )
    for cue in cues:
        key = cue["cue"]
        _fields(cue, "cue mode data_source layers", key)
        source = cue["data_source"]
        _require(
            source is None or isinstance(source, str) and source in chapter.experiments, f"{key}: unknown experiment"
        )
        layers = cue["layers"]
        _require(
            isinstance(layers, list) and cue["mode"] == ("hybrid" if layers else "native"),
            f"{key}: mode/layers mismatch",
        )
        seen = set()
        for layer in layers:
            _require(isinstance(layer, dict), f"{key}: expected a layer object")
            fmt = layer.get("format", "png")
            _require(fmt in ("png", "svg", "mp4"), f"{key}: unsupported layer format")
            fields = "id provider asset size slot anchor motion fallback"
            if "format" in layer:
                fields += " format"
            if fmt == "mp4":
                fields += " duration"
            _fields(layer, fields, key)
            _require(fmt == "png" or layer["provider"] == "local", f"{key}: SVG and MP4 require local art")
            if fmt == "mp4":
                duration = layer["duration"]
                _require(
                    type(duration) in (float, int) and 0 < duration <= 600 and math.isfinite(duration),
                    f"{key}: expected clip duration in seconds (0, 600]",
                )
                _require(layer["motion"] == "still", f"{key}: clip playback requires still placement")
            _require(
                _name(layer["id"]) and layer["id"] not in seen and _name(layer["asset"]),
                f"{key}: invalid layer ID or asset",
            )
            seen.add(layer["id"])
            _require(layer["provider"] in ("canva", "local", "generated"), f"{key}: unknown provider")
            _require(_integers(layer["size"], 2) and min(layer["size"]) > 0, f"{key}: invalid image dimensions")
            _require(isinstance(layer["slot"], str) and layer["slot"] in style["layout"], f"{key}: unknown slot")
            _require(layer["anchor"] in ("center", "left", "right", "top", "bottom"), f"{key}: invalid anchor")
            _require(layer["motion"] in ("still", "fade"), f"{key}: invalid motion")
            _require(layer["fallback"] in ("native", "error"), f"{key}: invalid fallback")
    return Storyboard(style, {c["cue"]: c for c in cues}, {})


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            _require(key not in result, f"Duplicate field {key}")
            result[key] = value
        return result

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def load_storyboard(root, chapter, record=None):
    board = root / board_path(chapter)
    if not board.exists():
        return None
    style = root / STYLE
    result = validate_board(read_json(board), read_json(style), chapter)
    from course_kit.visuals import resolve_layer

    for key, cue in result.cues.items():
        for layer in cue["layers"]:
            result.assets[key, layer["id"]] = resolve_layer(root, layer, record or (lambda path: None))
    if record:
        record(style)
        record(board)
    return result


def command(args):
    try:
        root = project_root()
        chapter = load_part(args.part, root).chapter(args.chapter)
        board = root / board_path(chapter)
        if args.action == "init":
            for path, data in [(root / STYLE, DEFAULT_STYLE), (board, template(chapter))]:
                _require(path.resolve().is_relative_to(root), "Visual files must be inside the course")
                if not path.exists():
                    write_text_atomic(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        result = load_storyboard(root, chapter)
        _require(result is not None, "No storyboard. Run storyboard init first.")
        print(board)
        for segment in chapter.narration:
            cue = result.cues[segment.cue]
            print(segment.cue, cue["mode"], segment.text)
        return 0
    except (OSError, KeyError, ValueError) as error:
        print(f"Storyboard check failed. {error}")
        return 1


def add_parsers(sub):
    parser = sub.add_parser("storyboard", help="Create or check cue-level visual directions")
    parser.add_argument("action", choices=["init", "check"])
    parser.add_argument("--part", required=True)
    parser.add_argument("--chapter", required=True)
    parser.set_defaults(func=command)


def placement(style, layer, frame_width, frame_height):
    """Fit without stretching. Return width, height and center in Manim coordinates."""
    cw, ch = style["canvas"]
    x, y, w, h = style["layout"][layer["slot"]]
    iw, ih = layer["size"]
    sx, sy = frame_width / cw, frame_height / ch
    scale = min(w * sx / iw, h * sy / ih)
    width, height = iw * scale, ih * scale
    anchor = layer["anchor"]
    u = {"left": 0, "right": 1}.get(anchor, 0.5)
    v = {"top": 0, "bottom": 1}.get(anchor, 0.5)
    center_x = x * sx + width / 2 + u * (w * sx - width) - frame_width / 2
    center_y = frame_height / 2 - (y * sy + height / 2 + v * (h * sy - height))
    return width, height, (center_x, center_y, 0)
