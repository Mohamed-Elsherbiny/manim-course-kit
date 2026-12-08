"""``course-kit narrate``: offline narration with Kokoro-82M (set up once, preview, generate cue audio).

Usage (UV_NATIVE_TLS=1 may be needed behind a TLS-inspecting proxy):
    uv sync --group narration                                   # dependencies (once)
    uv run --group narration course-kit narrate setup           # download + verify model and voice (once)
    uv run course-kit narrate status --part part01              # what is current, stale or missing
    uv run course-kit narrate lexicon                           # spoken text wherever it differs from the captions
    uv run --group narration course-kit narrate preview         # 30-60 s preview in build/narration_preview
    uv run --group narration course-kit narrate generate --part part01 --chapter S01
    uv run --group narration course-kit narrate generate --part part01 --all [--dry-run]

``generate`` synthesizes only cues whose cache key (spoken text + model, voice and speech
settings) changed, copies the WAVs to assets/audio/<part>/<chapter>_<cue>.wav and records the
measured durations in assets/audio/<part>/narration_manifest.json. Re-render the chapter
afterwards (``course-kit render``) so the Manim cues follow the new durations.
Instructor recordings (WAVs not listed in the manifest) are never overwritten unless
--overwrite-recordings is given. The preview cues default to ``narration_preview`` in
``content/course.json`` (otherwise the first four cues of the part).
"""

from __future__ import annotations

import argparse
import json
import platform
import time

import numpy as np

from course_kit.narration import tts
from course_kit.registry import (
    CUE_PAD,
    WORDS_PER_SECOND,
    available_parts,
    load_course,
    load_part,
    parts_if_in_course,
    project_root,
)

PREVIEW_GAP_S = 0.6
SMOKE_TEXT = {
    "en": "Setup check: the narration engine works offline.",
    "fr": "Vérification : le moteur de narration fonctionne hors ligne.",
}


def _engine_factory(settings: tts.TTSSettings, device: str):
    state: dict = {}

    def get():
        if "engine" not in state:
            from course_kit.narration.kokoro_engine import KokoroEngine

            t0 = time.time()
            state["engine"] = KokoroEngine(settings, device=device)
            print(f"loaded {state['engine'].description} in {time.time() - t0:.1f} s", flush=True)
        return state["engine"]

    return get, state


def _chapters(args) -> list:
    part = load_part(args.part)
    if getattr(args, "all", False) or not args.chapter:
        return list(part.chapters)
    return [part.chapter(c) for c in args.chapter]


def _segments(args, settings, lexicon) -> list[tts.SpeechSegment]:
    segs = []
    for ch in _chapters(args):
        segs += tts.chapter_segments(ch, settings, lexicon)
    if getattr(args, "cue", None):
        segs = [s for s in segs if s.cue in args.cue]
    return segs


def cmd_setup(args) -> int:
    from course_kit.narration import kokoro_engine as ke

    settings = tts.TTSSettings.load()
    problems = ke.check_package_versions(settings)
    if problems:
        print("\n".join(problems))
        return 1
    record = ke.download_assets(settings)
    print(f"model assets in {ke.model_dir()} (revision {settings.revision[:8]}), SHA-256 verified:")
    for name, info in record["files"].items():
        print(f"  {name:<40} {info['bytes']:>11,d} B  {info['sha256'][:16]}…")
    engine = ke.KokoroEngine(settings, device=args.device)
    t0 = time.time()
    out = engine.synthesize(SMOKE_TEXT.get(load_course().language, SMOKE_TEXT["en"]))
    dt = time.time() - t0
    print(f"{engine.description}: {out.audio.size / engine.sample_rate:.2f} s of audio in {dt:.2f} s")
    print("setup OK")
    return 0


def _status_rows(chapters, settings: tts.TTSSettings, lexicon: tts.Lexicon):
    """``(chapter id, [(cue, status), ...])`` per chapter, one at a time (shared with the ``narration_status`` tool)."""
    for ch in chapters:
        manifest = tts.load_manifest(tts.manifest_path(ch.audio_path("c01").parent))
        yield (
            ch.id,
            [(seg.cue, tts.segment_status(seg, manifest)) for seg in tts.chapter_segments(ch, settings, lexicon)],
        )


def _status_line(chapter_id: str, row: list[tuple[str, str]]) -> str:
    return f"{chapter_id:<7} " + "  ".join(f"{cue}:{st}" for cue, st in row)


def _status_footer(counts: dict[str, int], settings: tts.TTSSettings) -> list[str]:
    return [
        "totals: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())),
        f"voice {settings.voice} · speed {settings.speed} · model {settings.model_label}",
    ]


def cmd_status(args) -> int:
    settings, lexicon = tts.TTSSettings.load(), tts.Lexicon.load()
    counts: dict[str, int] = {}
    for chapter_id, row in _status_rows(_chapters(args), settings, lexicon):
        for _, st in row:
            counts[st] = counts.get(st, 0) + 1
        print(_status_line(chapter_id, row))
    for line in _status_footer(counts, settings):
        print(line)
    return 0


def cmd_lexicon(args) -> int:
    settings, lexicon = tts.TTSSettings.load(), tts.Lexicon.load()
    used: set[str] = set()
    for part_id in available_parts():
        for ch in load_part(part_id).chapters:
            tts.chapter_segments(ch, settings, lexicon)  # rejects markup or equations in spoken text
            for c in ch.narration:
                cue_id = f"{part_id}/{ch.id}/{c.cue}"
                spoken, rules = lexicon.apply(c.text, cue_id)
                used |= {r.match for r in rules}
                if spoken != c.text:
                    print(f"{cue_id}: " + "; ".join(f"{r.match!r} -> {r.say!r}" for r in rules))
    unused = [r.match for r in lexicon.rules if r.match not in used]
    unused += [r.match for rs in lexicon.cue_rules.values() for r in rs if r.match not in used]
    if unused:
        print("unused rules:", ", ".join(unused))
    return 1 if unused else 0


def _report_segment(seg, meta, audio, sr) -> dict:
    m = tts.audio_metrics(audio, sr)
    speech_s = m["duration_s"] - m["lead_silence_s"] - m["tail_silence_s"]
    return {
        "cue": f"{seg.chapter_id}/{seg.cue}",
        "display_text": seg.display_text,
        "spoken_text": seg.spoken_text,
        "phonemes": [c["phonemes"] for c in meta["chunks"]],
        "espeak_fallback_words": sorted({w for c in meta["chunks"] for w in c["fallback_words"]}),
        "words": seg.words,
        "words_per_minute": round(60 * seg.words / speech_s, 1),
        "reading_estimate_s": round(seg.words / WORDS_PER_SECOND + CUE_PAD, 2),
        "synthesis_s": meta.get("synthesis_s"),
        **m,
    }


def preview_cues(part_id: str) -> list[str]:
    """``CHAPTER/CUE`` items: the course's configured preview, else the part's first four cues."""
    configured = load_course().narration_preview
    if configured.get("part") == part_id and configured.get("cues"):
        return list(configured["cues"])
    items = [f"{ch.id}/{c.cue}" for ch in load_part(part_id).chapters for c in ch.narration]
    return items[:4]


def cmd_preview(args) -> int:
    settings, lexicon = tts.TTSSettings.load(), tts.Lexicon.load()
    if args.speed is not None:
        settings.data["speech"]["speed"] = args.speed
    part_id = args.part or load_course().narration_preview.get("part") or next(iter(available_parts()))
    part = load_part(part_id)
    wanted = args.cues or preview_cues(part_id)
    segs = []
    for item in wanted:
        chapter_id, cue = item.split("/")
        segs += [s for s in tts.chapter_segments(part.chapter(chapter_id), settings, lexicon) if s.cue == cue]
    cache = tts.AudioCache()
    get_engine, state = _engine_factory(settings, args.device)
    rows, pieces = [], []
    gap = np.zeros(int(PREVIEW_GAP_S * settings.sample_rate), dtype=np.float32)
    for seg in segs:
        made = tts.ensure_cached(seg, settings, cache, get_engine)
        audio, sr = tts.read_wav(cache.wav(seg.key))
        row = _report_segment(seg, cache.meta(seg.key), audio, sr)
        rows.append(row)
        pieces += [audio, gap]
        state_word = "generated" if made else "cached"
        print(f"{row['cue']}: {state_word} {row['duration_s']:.2f} s, {row['words_per_minute']} wpm")
    root = project_root()
    out_dir = root / "build" / "narration_preview"
    tag = f"{settings.voice}_speed{settings.speed:g}"
    wav = out_dir / f"{part_id}_preview_{tag}.wav"
    tts.write_wav(wav, np.concatenate(pieces[:-1]), settings.sample_rate)
    total = tts.wav_duration(wav)
    engine = state.get("engine")
    report = {
        "file": str(wav.relative_to(root)),
        "duration_s": round(total, 2),
        "voice": settings.voice,
        "speed": settings.speed,
        "model": settings.model_label,
        "device": engine.description if engine else "all cues cached",
        "platform": f"{platform.system()} {platform.release()}, Python {platform.python_version()}",
        "segments": rows,
    }
    (out_dir / f"{part_id}_preview_{tag}.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"preview: {wav} ({total:.1f} s)")
    if not 30 <= total <= 60:
        print("note: preview is outside the 30-60 s target; choose other cues with --cues")
    return 0


def cmd_generate(args) -> int:
    if not args.all and not args.chapter:
        print("choose --chapter ID (repeatable) or --all")
        return 2
    settings, lexicon = tts.TTSSettings.load(), tts.Lexicon.load()
    segs = _segments(args, settings, lexicon)
    get_engine, _ = _engine_factory(settings, args.device)
    t0 = time.time()
    results = tts.generate_segments(
        segs,
        settings,
        tts.AudioCache(),
        get_engine,
        force=args.force,
        dry_run=args.dry_run,
        overwrite_recordings=args.overwrite_recordings,
    )
    if not args.cue:
        for ch in _chapters(args):
            names = {f"{ch.id}_{c.cue}" for c in ch.narration}
            for gone in tts.prune_manifest(ch.audio_path("c01").parent, ch.id, names, dry_run=args.dry_run):
                print(f"{gone}: {'would remove' if args.dry_run else 'removed'} (cue no longer in the script)")
    counts: dict[str, int] = {}
    for r in results:
        counts[r.action] = counts.get(r.action, 0) + 1
    print(", ".join(f"{k} {v}" for k, v in sorted(counts.items())), f"({time.time() - t0:.1f} s)")
    if any(r.action in {"generated", "restored"} for r in results):
        print("re-render the affected chapters so the cues follow the new audio durations")
    return 0


def add_parsers(sub) -> None:
    parts = parts_if_in_course()
    narrate = sub.add_parser(
        "narrate",
        help="offline Kokoro narration: setup, status, lexicon, preview, generate",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    nsub = narrate.add_subparsers(dest="narrate_command", required=True)

    def scope(p, chapters=True, default=parts[0] if parts else None):
        p.add_argument("--part", default=default, choices=parts or None)
        if chapters:
            p.add_argument("--chapter", action="append", help="chapter ID (repeatable)")

    def device(p):
        p.add_argument("--device", choices=["auto", "cpu", "cuda"], default="auto", help="auto = GPU if usable")

    p = nsub.add_parser("setup", help="download and verify the pinned model and voice, then run a smoke test")
    device(p)
    p.set_defaults(func=cmd_setup)
    p = nsub.add_parser("status", help="list cue audio status (no model needed)")
    scope(p)
    p.set_defaults(func=cmd_status)
    p = nsub.add_parser("lexicon", help="show cues whose spoken text differs from the displayed text")
    p.set_defaults(func=cmd_lexicon)
    p = nsub.add_parser("preview", help="synthesize a short preview with a quality report (does not touch assets)")
    scope(p, chapters=False, default=None)
    device(p)
    p.add_argument("--cues", nargs="+", help="CHAPTER/CUE items (default: narration_preview in content/course.json)")
    p.add_argument("--speed", type=float, help="try another speed without editing the settings file")
    p.set_defaults(func=cmd_preview)
    p = nsub.add_parser("generate", help="synthesize changed cues into assets/audio")
    scope(p)
    device(p)
    p.add_argument("--all", action="store_true", help="every chapter of the part")
    p.add_argument("--cue", action="append", help="limit to cue IDs such as c03 (repeatable)")
    p.add_argument("--force", action="store_true", help="re-synthesize even when cached")
    p.add_argument("--dry-run", action="store_true", help="report what would change")
    p.add_argument("--overwrite-recordings", action="store_true", help="replace instructor recordings")
    p.set_defaults(func=cmd_generate)
