"""Package rendered Manim chapters into stable, browser-ready app assets.

For each chapter:
1. find the Manim output for the chosen quality,
2. re-encode to MP4 (H.264, yuv420p, AAC when audio exists) with the ``moov`` atom at the
   front (``+faststart``) for progressive playback,
3. write ``assets/video/<part>/<chapter>.mp4`` (a stable name, independent of Manim's
   quality-dependent directories),
4. build chapter-local WebVTT captions starting at zero from the measured cue timings,
5. verify the result and return a report.

PyAV (bundled with Manim) is imported lazily, so :func:`build_vtt` works without it.
"""

from __future__ import annotations

import json
import struct
import textwrap
from fractions import Fraction
from pathlib import Path

from course_kit._atomic import write_text_atomic
from course_kit.registry import ChapterSpec, project_root

QUALITIES = {"draft": ("480p15", 854, 480, 15), "final": ("1080p30", 1920, 1080, 30)}
MAX_LINE = 48


def manim_output(scene_class: str, quality: str, part_id: str) -> Path:
    folder = QUALITIES[quality][0]
    return project_root() / "build" / "media" / "videos" / part_id / folder / f"{scene_class}.mp4"


def timing_file(chapter_id: str, quality: str) -> Path:
    return project_root() / "build" / "timings" / QUALITIES[quality][0] / f"{chapter_id}.json"


def top_level_atoms(path: Path) -> list[str]:
    atoms = []
    with path.open("rb") as f:
        while True:
            head = f.read(8)
            if len(head) < 8:
                break
            size, kind = struct.unpack(">I4s", head)
            if size == 1:
                size = struct.unpack(">Q", f.read(8))[0]
                f.seek(size - 16, 1)
            elif size == 0:
                atoms.append(kind.decode("latin1"))
                break
            else:
                f.seek(size - 8, 1)
            atoms.append(kind.decode("latin1"))
    return atoms


def probe(path: Path) -> dict:
    import av

    root = project_root()
    with av.open(str(path)) as c:
        v = c.streams.video[0]
        info = {
            "path": str(path.relative_to(root)) if path.is_relative_to(root) else str(path),
            "container_duration_s": round(c.duration / 1e6, 3) if c.duration else None,
            "video_codec": v.codec_context.name,
            "pix_fmt": v.codec_context.pix_fmt,
            "width": v.codec_context.width,
            "height": v.codec_context.height,
            "fps": float(v.average_rate) if v.average_rate else None,
            "audio_codecs": [a.codec_context.name for a in c.streams.audio],
        }
    atoms = top_level_atoms(path)
    info["atoms"] = atoms
    info["faststart"] = "moov" in atoms and "mdat" in atoms and atoms.index("moov") < atoms.index("mdat")
    return info


def transcode(src: Path, dst: Path, fps: int) -> None:
    """Re-encode to H.264/yuv420p (+AAC) with faststart so browsers can stream it."""
    import av

    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(".tmp.mp4")
    with av.open(str(src)) as inp, av.open(str(tmp), "w", options={"movflags": "+faststart"}) as out:
        vin = inp.streams.video[0]
        rate = Fraction(fps, 1)
        vout = out.add_stream("libx264", rate=rate)
        vout.width = vin.codec_context.width
        vout.height = vin.codec_context.height
        vout.pix_fmt = "yuv420p"
        vout.options = {"crf": "20", "preset": "medium", "profile": "high"}
        ain = inp.streams.audio[0] if inp.streams.audio else None
        aout = None
        if ain is not None:
            aout = out.add_stream("aac", rate=ain.codec_context.sample_rate or 48000)
            resampler = av.AudioResampler(format="fltp", layout="stereo", rate=aout.rate)
        streams = [vin] + ([ain] if ain is not None else [])
        n_video = 0
        for packet in inp.demux(*streams):
            for frame in packet.decode():
                if packet.stream.type == "video":
                    frame = frame.reformat(format="yuv420p")
                    frame.pts = n_video
                    frame.time_base = Fraction(1, 1) / rate
                    n_video += 1
                    for p in vout.encode(frame):
                        out.mux(p)
                elif aout is not None:
                    frame.pts = None
                    for rf in resampler.resample(frame):
                        for p in aout.encode(rf):
                            out.mux(p)
        for p in vout.encode():
            out.mux(p)
        if aout is not None:
            for p in aout.encode():
                out.mux(p)
    tmp.replace(dst)


def _ts(seconds: float) -> str:
    ms = round(seconds * 1000)
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"


def build_vtt(cues: list[dict], offset: float = 0.0) -> str:
    """Split each narration cue into short caption blocks timed by word share."""
    lines = ["WEBVTT", ""]
    n = 1
    for c in cues:
        start, end = c["start"] + offset, c["end"] + offset
        chunks = textwrap.wrap(c["text"], MAX_LINE, break_on_hyphens=False)
        blocks = ["\n".join(chunks[i : i + 2]) for i in range(0, len(chunks), 2)]
        words = [len(b.split()) for b in blocks]
        total = sum(words)
        speak_end = start + (end - start) * 0.97
        t0 = start
        for b, w in zip(blocks, words, strict=True):
            t1 = t0 + (speak_end - start) * w / total
            lines += [str(n), f"{_ts(t0)} --> {_ts(t1)}", b, ""]
            n += 1
            t0 = t1
    return "\n".join(lines)


def package_chapter(chapter: ChapterSpec, quality: str) -> dict:
    src = manim_output(chapter.scene_class, quality, chapter.part_id)
    tim = timing_file(chapter.id, quality)
    if not src.exists() or not tim.exists():
        return {"chapter": chapter.id, "status": f"missing render ({src.name} or timing)"}
    timing = json.loads(tim.read_text(encoding="utf-8"))
    transcode(src, chapter.video_path, QUALITIES[quality][3])
    chapter.caption_path.parent.mkdir(parents=True, exist_ok=True)
    write_text_atomic(chapter.caption_path, build_vtt(timing["cues"]), newline="\n")
    write_text_atomic(chapter.timing_path, json.dumps({**timing, "quality": quality}, indent=2), newline="\n")
    info = probe(chapter.video_path)
    w, h, fps = QUALITIES[quality][1:]
    problems = []
    if info["video_codec"] != "h264":
        problems.append("video codec is not H.264")
    if info["pix_fmt"] != "yuv420p":
        problems.append("pixel format is not yuv420p")
    if (info["width"], info["height"]) != (w, h):
        problems.append(f"size {info['width']}x{info['height']} != {w}x{h}")
    if info["fps"] is None or abs(info["fps"] - fps) > 0.01:
        problems.append(f"fps {info['fps']} != {fps}")
    if not info["faststart"]:
        problems.append("moov atom not before mdat")
    if timing["narrated"] and info["audio_codecs"] != ["aac"]:
        problems.append("narrated chapter without AAC audio")
    last_cue = max(c["end"] for c in timing["cues"])
    if info["container_duration_s"] and last_cue > info["container_duration_s"] + 0.1:
        problems.append("captions extend past the video end")
    return {
        "chapter": chapter.id,
        "status": "ok" if not problems else "; ".join(problems),
        "duration_s": info["container_duration_s"],
        "size": f"{info['width']}x{info['height']}@{info['fps']:g}",
        "codec": f"{info['video_codec']}/{info['pix_fmt']}",
        "audio": info["audio_codecs"] or "silent",
        "faststart": info["faststart"],
        "captions": len(timing["cues"]),
    }


def extract_frames(path: Path, times: list[float], out_dir: Path) -> list[Path]:
    import av

    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    with av.open(str(path)) as c:
        stream = c.streams.video[0]
        targets = sorted(times)
        i = 0
        for frame in c.decode(stream):
            if i >= len(targets):
                break
            if frame.time is not None and frame.time >= targets[i]:
                p = out_dir / f"{path.stem}_{targets[i]:06.1f}s.png"
                frame.to_image().save(p)
                written.append(p)
                i += 1
    return written
