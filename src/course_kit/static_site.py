"""Build learner-only HTML from an explicit allowlist. No source tree copying."""

import json
import re
from html import escape
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile

from course_kit import distribution, practice, registry
from course_kit.authoring.artifacts import captions_match, read_timing, timing_mismatches

STYLE = """body{font:1.12rem/1.6 system-ui;color:#162f38;margin:3rem auto;padding:0 6%;max-width:48rem}
a{color:#10665c}video,textarea{width:100%;border-radius:.5rem}textarea{font:inherit}
article{border-top:1px solid #d5dddd;margin-top:2rem}p{white-space:pre-wrap}label{display:block}
fieldset{border:1px solid #aacaca;border-radius:.5rem}nav{background:#edf7f4;padding:1rem}
"""


def chapters(root):
    root = root.resolve()

    def safe(path):
        if not path.resolve().is_relative_to(root):
            raise ValueError("A published file points outside the course.")

    safe(root / registry.COURSE_FILE)
    course = registry._read_course(str(root))
    for pid in course.parts:
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", pid):
            raise ValueError("Invalid part identifier.")
        folder = root / "content" / pid
        safe(folder / "lesson.json")
        for entry in json.loads((folder / "lesson.json").read_text(encoding="utf-8"))["chapters"]:
            if not re.fullmatch(r"[a-zA-Z0-9_-]+", entry["id"]):
                raise ValueError("Invalid lesson identifier.")
            safe(folder / "narration" / (entry["id"] + ".json"))
        part = registry._read_part(pid, str(root), course)
        for ch in part.chapters:
            for path in (ch.video_path, ch.caption_path, ch.timing_path):
                safe(path)
            yield ch, part.activities.get(ch.activity_id, {}).get("try_this", [])


def delivery_plan(root):
    """Read only local metadata. No uploads, credentials, hashing or media downloads."""
    items = []
    total = 0
    seen = set()
    for ch, _ in chapters(root):
        key = f"{ch.part_id}-{ch.id}"
        if key in seen:
            raise ValueError(f"Duplicate media name {key}. Rename the conflicting chapter before publishing.")
        seen.add(key)
        required = (ch.video_path, ch.caption_path, ch.timing_path)
        missing = [p.suffix for p in required if not p.is_file() or not p.stat().st_size]
        size = sum(p.stat().st_size for p in required[:2] if p.is_file())
        total += size
        items.append(
            {
                "part": ch.part_id,
                "chapter": ch.id,
                "media_bytes": size,
                "missing_or_empty": missing,
                "objects": [f"{ch.part_id}-{ch.id}{ext}" for ext in (".mp4", ".vtt")],
            }
        )
    return {"media_bytes": total, "chapters": items}


def practice_cards(root):
    """Draft editable prompts from learner-visible data only."""
    cards = []
    for ch, tasks in chapters(root):
        cards.append(practice_card(ch, tasks))
    return cards


def practice_card(ch, tasks):
    prompt = next((t for t in tasks if isinstance(t, str) and t.strip()), None)
    if not prompt:
        prompt = ch.prediction.get("question") or ch.objective
    return {
        "part": ch.part_id,
        "chapter": ch.id,
        "objective": ch.objective,
        "prerequisites": list(ch.prerequisites),
        "using": prompt,
        "explaining": f"How would you justify your answer? {ch.reflection.get('question') or ch.title}",
        "review": "draft",
    }


def practice_choices(ch, tasks):
    card = practice_card(ch, tasks)
    parts = ["<section><h3>Choose your next step</h3>"]
    for rating in practice.RATINGS:
        label, prompt = practice.guidance(card, rating)
        parts.append(f"<details><summary>{escape(label)}</summary><p>{escape(prompt)}</p></details>")
    return "".join(parts) + "</section>"


def question(name, q, i, body):
    if not q.get("question"):
        return
    body.append(f"<fieldset><legend>{escape(q['question'])}</legend>")
    for option in q.get("options", []):
        body.append(f'<label><input type="radio" name="{name}-{i}"> {escape(option)}</label>')
    body.append("</fieldset>")


def export(root, out, *, media="bundled", profile=None):
    if media not in ("bundled", "external", "text"):
        raise ValueError("Choose bundled, external or text.")
    if media == "external":
        delivery_plan(root)
    body = []
    nav = []
    files = []
    previous = {}
    for i, (ch, tasks) in enumerate(chapters(root), 1):
        title = escape(ch.title)
        nav.append(f'<li><a href="#lesson-{i}">{title}</a></li>')
        body.append(f'<article id="lesson-{i}"><h2>{title}</h2><p>{escape(ch.objective)}</p>')
        if ch.prerequisites:
            links = []
            for ref in ch.prerequisites:
                if ref not in previous:
                    raise ValueError(f"{ch.id} needs an earlier chapter {ref}. Check prerequisites.")
                number, label = previous[ref]
                links.append(f'<a href="#lesson-{number}">{label}</a>')
            body.append("<aside>Review first · " + " · ".join(links) + "</aside>")
        previous[ch.id] = (i, title)
        question("predict", ch.prediction, i, body)
        if media != "text":
            if not all(p.is_file() and p.stat().st_size for p in (ch.video_path, ch.caption_path, ch.timing_path)):
                raise ValueError(f"{ch.id} needs video, captions and timing. Build it or choose text only.")
            timing = read_timing(ch.timing_path)
            if timing_mismatches(ch, timing) or not captions_match(ch, timing):
                raise ValueError(f"Rebuild {ch.id} before exporting.")
            video, captions = f"media/{i}.mp4", f"media/{i}.vtt"
            if media == "external":
                video, captions = distribution.media_urls(profile, ch)
                distribution.verify(ch.video_path, video)
                distribution.verify(ch.caption_path, captions)
            else:
                files.extend([(ch.video_path, video), (ch.caption_path, captions)])
            body.append(
                f'<video preload="metadata" controls crossorigin="anonymous" src="{escape(video)}">'
                f'<track kind="captions" src="{escape(captions)}" default></video>'
            )
        body.append(f"<p>{escape(ch.transcript_text)}</p>")
        for prompt in tasks:
            body.append(f"<p>{escape(prompt)}</p>")
        question("reflect", ch.reflection, i, body)
        if ch.prerequisites:
            body.append("<details><summary>Need more practice?</summary>")
            body.append("Revisit " + " · ".join(links) + " and explain what changed in your prediction.</details>")
        body.append('<label>Explain your reasoning<textarea rows="3"></textarea></label>')
        body.append(practice_choices(ch, tasks))
        body.append('<a href="#contents">Back to lessons</a></article>')
    if not nav:
        raise ValueError("No lessons found.")
    html = f"""<!doctype html><html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Lessons</title><style>{STYLE}</style><main><h1>Lessons</h1>
<nav id="contents"><ol>{"".join(nav)}</ol></nav>
<p>Practice locally. Responses are not saved or graded. Use the course app for simulations.</p>
{"".join(body)}</main></html>"""
    with ZipFile(out, "x", compression=ZIP_STORED, allowZip64=True) as archive:
        archive.writestr("index.html", html)
        for path, name in files:
            archive.write(path, name)


def command(args):
    root = registry.project_root()
    if getattr(args, "plan", False) or getattr(args, "cards", False):
        report = delivery_plan(root) if args.plan else practice_cards(root)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    if args.preview:
        for ch, tasks in chapters(root):
            print(ch.id, ch.title, "· static activity", tasks or ch.objective)
        print("Python labs and graded submissions stay in Streamlit.")
        return 0
    profile = json.loads(args.profile.read_text(encoding="utf-8")) if args.profile else None
    export(root, args.out, media="external" if profile else "text" if args.text_only else "bundled", profile=profile)
    return 0


def add_parsers(sub):
    p = sub.add_parser("site", help="Export a learner-only static website ZIP")
    p.add_argument("--out", type=Path, default=Path("lessons.zip"))
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--text-only", action="store_true")
    mode.add_argument(
        "--profile", type=Path, help="Public media profile. Connects to the configured storage for checks."
    )
    report = p.add_mutually_exclusive_group()
    report.add_argument("--preview", action="store_true")
    report.add_argument("--plan", action="store_true", help="Print media size and required object names as JSON")
    report.add_argument("--cards", action="store_true", help="Print editable draft practice prompts as JSON")
    p.set_defaults(func=command)
