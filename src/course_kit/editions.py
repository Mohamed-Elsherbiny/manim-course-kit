"""Pair reviewed source hashes with an independently authored French course."""

import json
from pathlib import Path

from course_kit.authoring.artifacts import captions_match, read_timing, timing_mismatches
from course_kit.distribution import digest
from course_kit.registry import load_course, load_part, project_root


def compare(source, target, terms, media=True):
    if (load_course(source).language, load_course(target).language) != ("en", "fr"):
        raise ValueError("Expected separate English and French roots")
    if list(load_course(source).parts) != list(load_course(target).parts):
        raise ValueError("Part IDs differ")
    record = {}
    source, target = source.resolve(), target.resolve()
    for part in load_course(source).parts:
        a, b = (load_part(part, r) for r in (source, target))
        if a.chapter_ids() != b.chapter_ids():
            raise ValueError("Chapter IDs differ")
        for en, fr in zip(a.chapters, b.chapters, strict=True):
            name = f"{part}/{en.id}"
            if [x.cue for x in en.narration] != [x.cue for x in fr.narration]:
                raise ValueError(f"{name} cue IDs differ")
            if en.equations != fr.equations or en.experiments != fr.experiments or len(en.labels) != len(fr.labels):
                raise ValueError(f"{name} equations, experiment IDs or label count differ")
            for x, y in zip(en.narration, fr.narration, strict=True):
                if x.text == y.text:
                    raise ValueError(f"Check untranslated cue {name}/{x.cue}")
                for word, translation in terms.items():
                    if word.casefold() in x.text.casefold() and translation.casefold() not in y.text.casefold():
                        raise ValueError(f"{name}/{x.cue} missing term {translation}")
            if media:
                runs = []
                for lang, root, ch in (("en", source, en), ("fr", target, fr)):
                    t = read_timing(ch.timing_path)
                    if (
                        not ch.video_path.is_file()
                        or not ch.video_path.stat().st_size
                        or not t.get("narrated")
                        or timing_mismatches(ch, t)
                        or not captions_match(ch, t)
                    ):
                        raise ValueError(f"Rebuild {ch.video_path}")
                    for path in (ch.video_path, ch.timing_path, ch.caption_path):
                        record[lang + "/" + path.relative_to(root).as_posix()] = digest(path)
                    runs.append(t.get("experiments", {}))
                if runs[0] != runs[1] or any(not runs[0].get(k) for k in en.experiments):
                    raise ValueError(f"Different experiment data in {name}")
    for lang, root in (("en", source), ("fr", target)):
        for path in sorted((root / "content").rglob("*.json")):
            record[lang + "/" + path.relative_to(root).as_posix()] = digest(path)
    return {"terms": terms, "files": record}


def command(args):
    record = compare(
        project_root(), args.french, json.loads(args.terms.read_text(encoding="utf-8")) if args.terms else {}
    )
    if args.record:
        with args.review.open("x", encoding="utf-8") as f:
            json.dump(record, f, indent=2, ensure_ascii=False)
    elif json.loads(args.review.read_text(encoding="utf-8")) != record:
        raise ValueError("Translation review is stale. Review edits and record a new snapshot.")
    return 0


def add_parsers(sub):
    p = sub.add_parser("editions", help="Check English and French course alignment")
    p.add_argument("french", type=Path)
    p.add_argument("--terms", type=Path)
    p.add_argument("--review", type=Path, required=True)
    p.add_argument("--record", action="store_true")
    p.set_defaults(func=command)
