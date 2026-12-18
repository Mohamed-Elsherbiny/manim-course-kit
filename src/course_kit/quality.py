"""Timestamped, local visual checks. Coordinates are normalized from the top left."""

import json
from itertools import combinations

from course_kit._atomic import write_text_atomic
from course_kit.authoring.artifacts import captions_match, read_timing, timing_mismatches
from course_kit.registry import load_part, project_root
from course_kit.storyboard import DEFAULT_STYLE


def luminance(color):
    rgb = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    values = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
    return sum(a * b for a, b in zip(values, (0.2126, 0.7152, 0.0722), strict=True))


def caption_bounds(style=None):
    """Use the same exact caption rectangle with or without a storyboard."""
    if style is None:
        style = DEFAULT_STYLE
    width, height = style["canvas"]
    x, y, w, h = style["captions"]
    return [x / width, y / height, (x + w) / width, (y + h) / height]


def geometry(objects, background, captions=None):
    if captions is None:
        captions = caption_bounds()

    def intersection(a, b):
        return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))

    for i, obj in enumerate(objects):
        box = obj["box"]
        if min(box) < -0.001 or max(box) > 1.001:
            yield "clipping", str(i)
        if intersection(box, captions) > 0:
            yield "captions", str(i)
        if obj["size"] < 18:
            yield "small_type", str(i)
        a, b = sorted([luminance(background), luminance(obj["color"])])
        if (b + 0.05) / (a + 0.05) < 3:
            yield "contrast", str(i)
    for (i, a), (j, b) in combinations(enumerate(objects), 2):
        a, b = a["box"], b["box"]
        if intersection(a, b) > 0.15 * min(intersection(a, a), intersection(b, b)):
            yield "overlap", f"{i},{j}"


def capture(scene):
    from manim import MathTex, Text

    def labels(obj):
        if isinstance(obj, (Text, MathTex)):
            yield obj
        else:
            for child in obj.submobjects:
                yield from labels(child)

    w, h = scene.camera.frame_width, scene.camera.frame_height
    result = []
    for group in scene.mobjects:
        for obj in labels(group):
            if obj.width <= 0 or obj.height <= 0:
                continue
            x, y, _ = obj.get_center()
            result.append(
                dict(
                    box=[
                        round(v, 5)
                        for v in (
                            0.5 + (x - obj.width / 2) / w,
                            0.5 - (y + obj.height / 2) / h,
                            0.5 + (x + obj.width / 2) / w,
                            0.5 - (y - obj.height / 2) / h,
                        )
                    ],
                    size=round(float(obj.font_size), 2),
                    color=obj.get_color().to_hex(),
                )
            )
    return result


def inspect(timing, exceptions=None):
    findings = []
    exceptions = exceptions or {}
    for cue in timing["cues"]:
        key = cue["cue"]

        def add(kind, detail, at=cue["start"], key=key):
            identifier = f"{key}/{kind}/{detail}"
            reason = exceptions.get(identifier)
            if reason is not None and (not isinstance(reason, str) or not reason.strip()):
                raise ValueError(f"Explain exception {identifier}")
            findings.append(dict(cue=key, seconds=round(at, 3), issue=kind, detail=detail, exception=reason))

        duration = cue["end"] - cue["start"]
        if duration <= 0 or len(cue["text"].split()) > duration * 3:
            add("pace", "over 180 words per minute")
        if (cue.get("audio_duration_s") or 0) > duration + 0.05:
            add("speech", "audio overruns cue")
        if not cue.get("layout"):
            add("unmeasured", "render again for geometry")
        seen = set()
        for sample in cue.get("layout", []):
            for issue in geometry(sample["objects"], sample["background"], sample["captions"]):
                if issue not in seen:
                    add(*issue, at=sample["time"])
                    seen.add(issue)
    return findings


def audit(root, chapter):
    import av

    timing = read_timing(chapter.timing_path)
    folder = root / "build/quality" / chapter.part_id / chapter.id
    folder.mkdir(parents=True, exist_ok=True)
    exception_path = root / "content" / chapter.part_id / "quality" / f"{chapter.id}.json"
    exceptions = json.loads(exception_path.read_text(encoding="utf-8")) if exception_path.exists() else {}
    if not isinstance(exceptions, dict):
        raise ValueError("Expected an object of quality exceptions")
    problems = inspect(timing, exceptions)

    def issue(kind, detail):
        problems.append(dict(cue=None, seconds=0, issue=kind, detail=detail, exception=None))

    for mismatch in timing_mismatches(chapter, timing):
        issue("stale", str(mismatch))
    if not captions_match(chapter, timing):
        issue("captions", "Regenerate WebVTT")
    for key in chapter.experiments:
        if not timing.get("experiments", {}).get(key):
            issue("experiment", key)
    targets = []
    for cue in timing["cues"]:
        for label, f in (("start", 0.05), ("motion", 0.5), ("end", 0.95)):
            targets.append((cue["start"] + f * (cue["end"] - cue["start"]), cue["cue"], label))
    frames = []
    with av.open(str(chapter.video_path)) as video:
        stream = video.streams.video[0]
        if (stream.width, stream.height) != (timing["pixel_width"], timing["pixel_height"]):
            issue("resolution", "Video dimensions differ from timing")
        if timing.get("narrated") and not video.streams.audio:
            issue("speech", "No audio track")
        for frame in video.decode(video=0):
            if frame.time is None:
                continue
            while len(frames) < len(targets) and frame.time >= targets[len(frames)][0]:
                _, cue, label = targets[len(frames)]
                name = f"{len(frames):04d}-{label}.png"
                frame.to_image().save(folder / name)
                frames.append(dict(cue=cue, seconds=round(frame.time, 3), phase=label, file=name))
            if len(frames) == len(targets):
                break
    if len(frames) != len(targets):
        issue("duration", "Missing video frames")
    report = {"chapter": chapter.id, "frames": frames, "findings": problems}
    write_text_atomic(folder / "report.json", json.dumps(report, indent=2))
    return report


def command(args):
    try:
        chapter = load_part(args.part).chapter(args.chapter)
        if args.reviewer:
            from course_kit.factory.teaching import review

            if not args.model:
                raise ValueError("Choose a vision model with --model.")
            print(
                review(
                    project_root(),
                    chapter,
                    args.reviewer,
                    args.model,
                    args.endpoint,
                    rounds=args.rounds,
                    ceiling=args.call_cents,
                    budget=args.budget_cents,
                )
            )
            return 0
        report = audit(project_root(), chapter)
        count = sum(not r["exception"] for r in report["findings"])
        print(f"{len(report['frames'])} frames, {count} open findings in build/quality/{args.part}/{args.chapter}")
        return int(bool(count))
    except (OSError, ValueError, KeyError, ImportError, RuntimeError) as error:
        print(f"Quality check failed. Install the render extra and package the chapter. {error}")
        return 1


def add_parsers(sub):
    p = sub.add_parser("quality", help="Sample packaged video and check recorded scene geometry")
    p.add_argument("--part", required=True)
    p.add_argument("--chapter", required=True)
    p.add_argument("--reviewer", choices=["local", "compatible"], help="Send sampled frames and narration for review")
    p.add_argument("--model")
    p.add_argument("--endpoint")
    p.add_argument("--rounds", type=int, default=1)
    p.add_argument("--call-cents", type=int, default=0)
    p.add_argument("--budget-cents", type=int, default=0)
    p.set_defaults(func=command)
