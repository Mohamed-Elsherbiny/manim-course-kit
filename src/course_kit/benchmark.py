"""Read-only comparison of packaged chapters. No renderer or design service required."""

import hashlib
import json
from pathlib import Path

from course_kit.authoring.artifacts import captions_match, read_timing, render_inputs_changed
from course_kit.registry import available_parts, load_part, project_root
from course_kit.storyboard import load_storyboard


def snapshot(root):
    chapters = {}
    for part in available_parts(root):
        for ch in load_part(part, root).chapters:
            timing = read_timing(ch.timing_path)
            cues = [(c.cue, c.text) for c in ch.narration]
            saved = [(c["cue"], c["text"]) for c in timing["cues"]]
            experiments = timing.get("experiments", {})
            if (timing["chapter_id"], timing["part_id"]) != (ch.id, part) or saved != cues:
                raise ValueError(f"{ch.id}: narration or chapter mismatch")
            if not captions_match(ch, timing):
                raise ValueError(f"{ch.id}: WebVTT differs from timing")
            if not all(experiments.get(k) for k in ch.experiments):
                raise ValueError(f"{ch.id}: missing experiment fingerprint")
            board = load_storyboard(root, ch)
            assets = [path for path in board.assets.values() if path] if board else []
            chapters[f"{part}/{ch.id}"] = {
                "cue_count": len(cues),
                "script": hashlib.sha256(json.dumps(cues).encode()).hexdigest(),
                "experiments": experiments,
                "frame": [timing["pixel_width"], timing["pixel_height"], timing["frame_rate"]],
                "duration_s": round(timing["duration"], 3),
                "scene_seconds": timing.get("scene_seconds"),
                "layer_uses": len(assets),
                "unique_files": len(set(assets)),
                "media_present": ch.video_path.is_file() and ch.video_path.stat().st_size > 0,
                "changed_inputs": render_inputs_changed(ch, timing),
            }
    return {"version": 1, "chapters": chapters}


def compare(before, after):
    if before["version"] != after["version"] or before["chapters"].keys() != after["chapters"].keys():
        raise ValueError("Benchmark versions or chapter sets differ.")
    result = {}
    for name, current in after["chapters"].items():
        prior = before["chapters"][name]
        for field in ("script", "experiments", "frame"):
            if current[field] != prior[field]:
                raise ValueError(f"{name}: {field} changed")
        for record in (prior, current):
            if not record["media_present"] or record["changed_inputs"] != []:
                raise ValueError(f"{name}: need current media and verified render inputs in both snapshots")
        elapsed = [row["scene_seconds"] for row in (prior, current)]
        result[name] = {
            "scene_seconds_delta": None if None in elapsed else round(elapsed[1] - elapsed[0], 3),
            "duration_delta_s": round(current["duration_s"] - prior["duration_s"], 3),
            "layer_uses": current["layer_uses"],
            "repeated_uses": current["layer_uses"] - current["unique_files"],
        }
    return result


def command(args):
    import sys

    try:
        report = snapshot(project_root())
        if args.baseline:
            report = compare(json.loads(args.baseline.read_text(encoding="utf-8")), report)
        print(json.dumps(report, indent=2))
        return 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        print(f"Benchmark failed. {error}", file=sys.stderr)
        return 1


def add_parsers(sub):
    parser = sub.add_parser("benchmark", help="Report packaged cue, experiment, media and timing evidence as JSON")
    parser.add_argument("--baseline", type=Path, help="Compare against a previous benchmark JSON file")
    parser.set_defaults(func=command)
