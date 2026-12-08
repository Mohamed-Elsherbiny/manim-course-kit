"""Narration synthesis support that needs only the standard library and NumPy.

The spoken text of a cue is its displayed narration text (``content/<part>/narration/<chapter>.json``)
after the pronunciation substitutions of ``content/pronunciation.json``. Animation beats, equations
and on-screen labels live in separate fields and are never sent to the speech engine.

Every synthesized cue is identified by a key that hashes its spoken text together with all
model, voice, speech and audio settings of ``content/narration_tts.json``. Audio is cached by that
key, so only cues whose key changed are synthesized again. Each part keeps a manifest
(``assets/audio/<part>/narration_manifest.json``) with the key, both texts and the measured
duration of every generated WAV; the Manim cue system uses it to reject stale audio.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
import wave
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Protocol

import numpy as np

from course_kit._atomic import copy_atomic, write_text_atomic
from course_kit.registry import ChapterSpec, project_root

SETTINGS_FILE = Path("content") / "narration_tts.json"
LEXICON_FILE = Path("content") / "pronunciation.json"
MANIFEST_NAME = "narration_manifest.json"
CACHE_DIR = Path("build") / "tts_cache"
KEY_FORMAT = 1
# Characters that indicate equations, markup or directions rather than speakable prose.
UNSPEAKABLE = re.compile(r"[\\^_{}$=<>|*#\[\]]")
_DOC_KEYS = {"description", "notes"}


def _canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _strip_docs(obj):
    if isinstance(obj, dict):
        return {k: _strip_docs(v) for k, v in obj.items() if k not in _DOC_KEYS}
    if isinstance(obj, list):
        return [_strip_docs(v) for v in obj]
    return obj


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- settings


@dataclass(frozen=True)
class TTSSettings:
    """Voice, model and generation settings shared by every narration cue."""

    data: dict
    path: Path

    @classmethod
    def load(cls, root: Path | None = None) -> TTSSettings:
        path = (root or project_root()) / SETTINGS_FILE
        return cls(json.loads(path.read_text(encoding="utf-8")), path)

    @property
    def fingerprint(self) -> str:
        """Hash of every setting that can change the audio (documentation fields excluded)."""
        return _sha256(_canonical(_strip_docs(self.data)))

    engine = property(lambda self: self.data["engine"])
    package_versions = property(lambda self: dict(self.data["package_versions"]))
    repo_id = property(lambda self: self.data["model"]["repo_id"])
    revision = property(lambda self: self.data["model"]["revision"])
    weights_file = property(lambda self: self.data["model"]["weights_file"])
    weights_sha256 = property(lambda self: self.data["model"]["weights_sha256"])
    config_sha256 = property(lambda self: self.data["model"]["config_sha256"])
    voice = property(lambda self: self.data["voice"]["name"])
    voice_sha256 = property(lambda self: self.data["voice"]["sha256"])
    lang_code = property(lambda self: self.data["voice"]["lang_code"])
    # English G2P (misaki) tags words with a spaCy model; other languages (espeak-ng G2P) have none.
    spacy_model = property(lambda self: self.data.get("g2p", {}).get("spacy_model"))
    spacy_model_version = property(lambda self: self.data.get("g2p", {}).get("spacy_model_version"))
    spacy_wheel_url = property(lambda self: self.data.get("g2p", {}).get("spacy_wheel_url"))
    spacy_wheel_sha256 = property(lambda self: self.data.get("g2p", {}).get("spacy_wheel_sha256"))
    speed = property(lambda self: float(self.data["speech"]["speed"]))
    seed = property(lambda self: int(self.data["speech"]["seed"]))
    max_chunk_chars = property(lambda self: int(self.data["speech"]["max_chunk_chars"]))
    chunk_pause_s = property(lambda self: float(self.data["speech"]["chunk_pause_s"]))
    sample_rate = property(lambda self: int(self.data["audio"]["sample_rate"]))
    lead_silence_s = property(lambda self: float(self.data["audio"]["lead_silence_s"]))
    tail_silence_s = property(lambda self: float(self.data["audio"]["tail_silence_s"]))
    trim_threshold_db = property(lambda self: float(self.data["audio"]["trim_threshold_dbfs"]))
    target_rms_dbfs = property(lambda self: float(self.data["audio"]["target_active_rms_dbfs"]))
    peak_ceiling_dbfs = property(lambda self: float(self.data["audio"]["peak_ceiling_dbfs"]))
    limiter_window_s = property(lambda self: float(self.data["audio"]["limiter_window_s"]))

    @property
    def model_label(self) -> str:
        return f"{self.repo_id}@{self.revision[:8]}"


# --------------------------------------------------------------------------- pronunciation


@dataclass(frozen=True)
class PronunciationRule:
    """Replace ``match`` (a whole-word literal, or a regular expression) by ``say`` in spoken text."""

    match: str
    say: str
    regex: bool = False
    note: str = ""

    def pattern(self) -> str:
        return self.match if self.regex else rf"(?<!\w){re.escape(self.match)}(?!\w)"


@dataclass(frozen=True)
class Lexicon:
    """Pronunciation substitutions, kept apart from the displayed narration text.

    ``rules`` apply to every cue; ``cue_rules`` (keyed ``part/chapter/cue``) apply to one cue and
    take precedence. Substitution is a single left-to-right pass, so replacements are never
    substituted again; among global literal rules the longer phrase wins. In a regex rule,
    ``\\1``…``\\9`` in ``say`` refer to that rule's own groups.
    """

    rules: tuple[PronunciationRule, ...] = ()
    cue_rules: dict[str, tuple[PronunciationRule, ...]] = field(default_factory=dict)

    @classmethod
    def load(cls, root: Path | None = None) -> Lexicon:
        path = (root or project_root()) / LEXICON_FILE
        if not path.exists():
            return cls()
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls.from_dict(data)

    @classmethod
    def from_dict(cls, data: dict) -> Lexicon:
        def rule(d: dict) -> PronunciationRule:
            r = PronunciationRule(d["match"], d["say"], bool(d.get("regex", False)), d.get("note", ""))
            if not r.match or not r.say.strip():
                raise ValueError(f"pronunciation rule needs 'match' and 'say': {d}")
            re.compile(r.pattern())
            return r

        return cls(
            rules=tuple(rule(d) for d in data.get("rules", ())),
            cue_rules={k: tuple(rule(d) for d in v) for k, v in data.get("cues", {}).items()},
        )

    def rules_for(self, cue_id: str) -> list[PronunciationRule]:
        global_rules = sorted(self.rules, key=lambda r: 0 if r.regex else -len(r.match))
        return [*self.cue_rules.get(cue_id, ()), *global_rules]

    def apply(self, text: str, cue_id: str = "") -> tuple[str, list[PronunciationRule]]:
        rules = self.rules_for(cue_id)
        if not rules:
            return text, []
        combined = re.compile("|".join(f"(?P<r{i}>{r.pattern()})" for i, r in enumerate(rules)))
        used: list[PronunciationRule] = []

        def substitute(m: re.Match) -> str:
            name = next(n for n, v in m.groupdict().items() if v is not None)
            r = rules[int(name[1:])]
            used.append(r)
            if not r.regex:
                return r.say
            base = combined.groupindex[name]
            return re.sub(r"\\(\d)", lambda g: m.group(base + int(g.group(1))) or "", r.say)

        return combined.sub(substitute, text), used


# --------------------------------------------------------------------------- segments


@dataclass(frozen=True)
class SpeechSegment:
    """One narration cue: what is displayed, what is spoken, and where its audio goes."""

    part_id: str
    chapter_id: str
    cue: str
    beat: str
    display_text: str
    spoken_text: str
    key: str
    audio_path: Path

    @property
    def name(self) -> str:
        return f"{self.chapter_id}_{self.cue}"

    @property
    def cue_id(self) -> str:
        return f"{self.part_id}/{self.chapter_id}/{self.cue}"

    @property
    def words(self) -> int:
        return len(self.display_text.split())


def segment_key(spoken_text: str, settings: TTSSettings) -> str:
    return _sha256(_canonical({"format": KEY_FORMAT, "settings": settings.fingerprint, "spoken": spoken_text}))


def chapter_segments(chapter: ChapterSpec, settings: TTSSettings, lexicon: Lexicon) -> list[SpeechSegment]:
    part_id = chapter.part_id
    segments = []
    for c in chapter.narration:
        if UNSPEAKABLE.search(c.text):
            raise ValueError(f"{chapter.id} {c.cue}: narration text contains markup or an equation: {c.text!r}")
        spoken, _ = lexicon.apply(c.text, f"{part_id}/{chapter.id}/{c.cue}")
        segments.append(
            SpeechSegment(
                part_id=part_id,
                chapter_id=chapter.id,
                cue=c.cue,
                beat=c.beat,
                display_text=c.text,
                spoken_text=spoken,
                key=segment_key(spoken, settings),
                audio_path=chapter.audio_path(c.cue),
            )
        )
    return segments


def split_for_synthesis(text: str, max_chars: int) -> list[str]:
    """Group whole sentences into chunks of at most ``max_chars`` (a longer sentence stays whole)."""
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]
    chunks: list[str] = []
    for s in sentences:
        if chunks and len(chunks[-1]) + 1 + len(s) <= max_chars:
            chunks[-1] = f"{chunks[-1]} {s}"
        else:
            chunks.append(s)
    return chunks


# --------------------------------------------------------------------------- audio


def write_wav(path: Path, audio: np.ndarray, sample_rate: int) -> None:
    """Write mono 16-bit PCM atomically."""
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.round(np.clip(audio, -1.0, 1.0) * 32767.0).astype("<i2")
    tmp = path.with_suffix(".tmp.wav")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(pcm.tobytes())
    tmp.replace(path)


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as w:
        if w.getsampwidth() != 2:
            raise ValueError(f"{path}: expected 16-bit PCM")
        rate, channels = w.getframerate(), w.getnchannels()
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
    audio = pcm.reshape(-1, channels).mean(axis=1) / 32768.0
    return audio.astype(np.float32), rate


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def _db(x: float) -> float:
    return float(20 * np.log10(max(x, 1e-10)))


def _frame_levels(audio: np.ndarray, sample_rate: int, frame_s: float = 0.01) -> tuple[np.ndarray, np.ndarray]:
    n = max(1, int(sample_rate * frame_s))
    frames = audio[: audio.size // n * n].reshape(-1, n) if audio.size >= n else audio.reshape(1, -1)
    return np.abs(frames).max(axis=1), np.sqrt((frames.astype(np.float64) ** 2).mean(axis=1))


def trim_silence(audio: np.ndarray, sample_rate: int, threshold_dbfs: float) -> np.ndarray:
    peaks, _ = _frame_levels(audio, sample_rate)
    loud = np.flatnonzero(peaks > 10 ** (threshold_dbfs / 20))
    if loud.size == 0:
        return audio[:0]
    n = max(1, int(sample_rate * 0.01))
    return audio[loud[0] * n : min(audio.size, (loud[-1] + 1) * n)]


def finish_audio(chunks: Sequence[np.ndarray], settings: TTSSettings) -> np.ndarray:
    """Trim each chunk, join with a fixed pause, level to the target loudness and pad the edges."""
    sr = settings.sample_rate
    pause = np.zeros(int(round(settings.chunk_pause_s * sr)), dtype=np.float32)
    parts: list[np.ndarray] = []
    for c in chunks:
        trimmed = trim_silence(np.asarray(c, dtype=np.float32), sr, settings.trim_threshold_db)
        if trimmed.size:
            parts += [pause, trimmed] if parts else [trimmed]
    if not parts:
        raise ValueError("speech engine returned silence")
    audio = np.concatenate(parts)
    _, rms = _frame_levels(audio, sr)
    active = rms[rms > 10 ** (settings.trim_threshold_db / 20)]
    level = float(np.sqrt((active**2).mean())) if active.size else float(np.sqrt((audio**2).mean()))
    audio = audio * (10 ** (settings.target_rms_dbfs / 20) / max(level, 1e-9))
    audio = limit_peaks(audio, 10 ** (settings.peak_ceiling_dbfs / 20), max(1, int(settings.limiter_window_s * sr)))
    lead = np.zeros(int(round(settings.lead_silence_s * sr)), dtype=np.float32)
    tail = np.zeros(int(round(settings.tail_silence_s * sr)), dtype=np.float32)
    return np.concatenate([lead, audio.astype(np.float32), tail])


def limit_peaks(audio: np.ndarray, ceiling: float, window: int) -> np.ndarray:
    """Smooth look-ahead peak limiter: only brief transients above ``ceiling`` are attenuated.

    The required gain is min-filtered and then averaged over the same window, so the smoothed
    gain never exceeds the gain any sample in its neighbourhood needs, and the output peak stays
    at or below ``ceiling`` without hard clipping.
    """
    from scipy.ndimage import maximum_filter1d, minimum_filter1d, uniform_filter1d

    if float(np.abs(audio).max(initial=0.0)) <= ceiling:
        return audio
    need = np.minimum(1.0, ceiling / np.maximum(maximum_filter1d(np.abs(audio), window), 1e-12))
    gain = uniform_filter1d(minimum_filter1d(need, window), window)
    return np.clip(audio * gain, -ceiling, ceiling)


def audio_metrics(audio: np.ndarray, sample_rate: int, silence_dbfs: float = -45.0) -> dict:
    """Objective quality figures: level, clipping, edge silence and the longest internal pause."""
    peaks, rms = _frame_levels(audio, sample_rate)
    thr = 10 ** (silence_dbfs / 20)
    loud = np.flatnonzero(peaks > thr)
    frame_s = max(1, int(sample_rate * 0.01)) / sample_rate
    longest = run = 0
    if loud.size:
        for quiet in peaks[loud[0] : loud[-1] + 1] <= thr:
            run = run + 1 if quiet else 0
            longest = max(longest, run)
    active = rms[peaks > thr]
    return {
        "duration_s": round(audio.size / sample_rate, 3),
        "peak_dbfs": round(_db(float(np.abs(audio).max()) if audio.size else 0.0), 2),
        "active_rms_dbfs": round(_db(float(np.sqrt((active**2).mean())) if active.size else 0.0), 2),
        "clipped_samples": int((np.abs(audio) >= 0.999).sum()),
        "lead_silence_s": round(float(loud[0] * frame_s) if loud.size else audio.size / sample_rate, 3),
        "tail_silence_s": round(float((peaks.size - 1 - loud[-1]) * frame_s) if loud.size else 0.0, 3),
        "longest_pause_s": round(longest * frame_s, 3),
    }


# --------------------------------------------------------------------------- engine protocol and cache


@dataclass(frozen=True)
class ChunkAudio:
    audio: np.ndarray
    phonemes: str
    fallback_words: tuple[str, ...] = ()


class SpeechEngine(Protocol):
    sample_rate: int
    device: str

    def synthesize(self, text: str) -> ChunkAudio: ...


def render_segment(spoken_text: str, settings: TTSSettings, engine: SpeechEngine) -> tuple[np.ndarray, list[dict]]:
    """Synthesize one cue chunk by chunk and return finished audio plus per-chunk phonemes."""
    if engine.sample_rate != settings.sample_rate:
        raise ValueError(f"engine sample rate {engine.sample_rate} != configured {settings.sample_rate}")
    pieces, info = [], []
    for chunk in split_for_synthesis(spoken_text, settings.max_chunk_chars):
        out = engine.synthesize(chunk)
        pieces.append(out.audio)
        info.append({"text": chunk, "phonemes": out.phonemes, "fallback_words": list(out.fallback_words)})
    return finish_audio(pieces, settings), info


class AudioCache:
    """Content-addressed WAV cache keyed by :func:`segment_key`."""

    def __init__(self, root: Path | None = None):
        self.root = root or project_root() / CACHE_DIR

    def wav(self, key: str) -> Path:
        return self.root / key[:2] / f"{key}.wav"

    def meta_path(self, key: str) -> Path:
        return self.root / key[:2] / f"{key}.json"

    def has(self, key: str) -> bool:
        return self.wav(key).exists() and self.meta_path(key).exists()

    def meta(self, key: str) -> dict:
        return json.loads(self.meta_path(key).read_text(encoding="utf-8"))

    def store(self, key: str, audio: np.ndarray, sample_rate: int, meta: dict) -> None:
        write_wav(self.wav(key), audio, sample_rate)
        self.meta_path(key).write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")


def ensure_cached(
    segment: SpeechSegment,
    settings: TTSSettings,
    cache: AudioCache,
    get_engine: Callable[[], SpeechEngine],
    force: bool = False,
) -> bool:
    """Synthesize ``segment`` into the cache unless it is already there. Returns True if synthesized."""
    if cache.has(segment.key) and not force:
        return False
    engine = get_engine()
    t0 = time.perf_counter()
    audio, chunks = render_segment(segment.spoken_text, settings, engine)
    meta = {
        "key": segment.key,
        "spoken_text": segment.spoken_text,
        "settings_fingerprint": settings.fingerprint,
        "model": settings.model_label,
        "voice": settings.voice,
        "speed": settings.speed,
        "device": engine.device,
        "synthesis_s": round(time.perf_counter() - t0, 3),
        "chunks": chunks,
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    cache.store(segment.key, audio, settings.sample_rate, meta)
    return True


# --------------------------------------------------------------------------- manifests and status


def manifest_path(part_audio_dir: Path) -> Path:
    return part_audio_dir / MANIFEST_NAME


def load_manifest(path: Path) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"format": KEY_FORMAT, "segments": {}}


def save_manifest(path: Path, manifest: dict) -> None:
    manifest["segments"] = dict(sorted(manifest["segments"].items()))
    path.parent.mkdir(parents=True, exist_ok=True)
    write_text_atomic(path, json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", newline="\n")


def segment_status(segment: SpeechSegment, manifest: dict) -> str:
    """``missing`` | ``current`` | ``stale`` (synthesized from other text/settings) | ``recording``."""
    if not segment.audio_path.exists():
        return "missing"
    entry = manifest["segments"].get(segment.name)
    if entry is None:
        return "recording"
    return "current" if entry["key"] == segment.key else "stale"


@dataclass(frozen=True)
class SyncResult:
    segment: SpeechSegment
    action: str
    duration_s: float | None = None


def generate_segments(
    segments: Iterable[SpeechSegment],
    settings: TTSSettings,
    cache: AudioCache,
    get_engine: Callable[[], SpeechEngine],
    *,
    force: bool = False,
    dry_run: bool = False,
    overwrite_recordings: bool = False,
    log: Callable[[str], None] = print,
) -> list[SyncResult]:
    """Bring app audio up to date, synthesizing only cues whose key is not cached.

    Actions: ``current`` (untouched), ``recording`` (instructor recording kept), ``restored``
    (copied from cache), ``generated`` (synthesized). In a dry run they are prefixed ``would-``.
    """
    segments = list(segments)
    results: list[SyncResult] = []
    manifests: dict[Path, dict] = {}
    for seg in segments:
        mpath = manifest_path(seg.audio_path.parent)
        manifest = manifests.setdefault(mpath, load_manifest(mpath))
        status = segment_status(seg, manifest)
        if status == "current" and not force:
            results.append(SyncResult(seg, "current", manifest["segments"][seg.name]["duration_s"]))
            continue
        if status == "recording" and not overwrite_recordings:
            results.append(SyncResult(seg, "recording", round(wav_duration(seg.audio_path), 3)))
            continue
        cached = cache.has(seg.key) and not force
        if dry_run:
            results.append(SyncResult(seg, "would-restore" if cached else "would-generate"))
            continue
        generated = ensure_cached(seg, settings, cache, get_engine, force=force)
        seg.audio_path.parent.mkdir(parents=True, exist_ok=True)
        copy_atomic(cache.wav(seg.key), seg.audio_path)
        duration = round(wav_duration(seg.audio_path), 3)
        meta = cache.meta(seg.key)
        manifest["segments"][seg.name] = {
            "file": seg.audio_path.name,
            "key": seg.key,
            "beat": seg.beat,
            "display_text": seg.display_text,
            "spoken_text": seg.spoken_text,
            "duration_s": duration,
            "model": meta["model"],
            "voice": meta["voice"],
            "speed": meta["speed"],
            "settings_fingerprint": meta["settings_fingerprint"],
            "device": meta["device"],
            "phonemes": " | ".join(c["phonemes"] for c in meta["chunks"]),
            "generated_at": meta["generated_at"],
        }
        manifest["engine"] = settings.engine
        save_manifest(mpath, manifest)
        action = "generated" if generated else "restored"
        log(f"{seg.name}: {action} ({duration:.2f} s)")
        results.append(SyncResult(seg, action, duration))
    return results


def prune_manifest(part_audio_dir: Path, chapter_id: str, valid_names: set[str], dry_run: bool = False) -> list[str]:
    """Drop manifest entries (and their synthesized WAVs) for cues that no longer exist."""
    mpath = manifest_path(part_audio_dir)
    manifest = load_manifest(mpath)
    gone = [n for n in manifest["segments"] if n.startswith(f"{chapter_id}_") and n not in valid_names]
    if gone and not dry_run:
        for n in gone:
            (part_audio_dir / manifest["segments"].pop(n)["file"]).unlink(missing_ok=True)
        save_manifest(mpath, manifest)
    return gone


@lru_cache(maxsize=4)
def _cached_inputs(root: str) -> tuple[TTSSettings, Lexicon]:
    return TTSSettings.load(Path(root)), Lexicon.load(Path(root))


def cue_audio_info(chapter: ChapterSpec, cue: str, root: Path | None = None) -> dict:
    """Status of one cue's audio for the renderer: ``source`` is ``none``, ``recording`` or the TTS voice."""
    path = chapter.audio_path(cue)
    if not path.exists():
        return {"status": "missing", "source": "none", "path": path}
    settings, lexicon = _cached_inputs(str(root or project_root()))
    seg = next(s for s in chapter_segments(chapter, settings, lexicon) if s.cue == cue)
    manifest = load_manifest(manifest_path(path.parent))
    status = segment_status(seg, manifest)
    source = "recording" if status == "recording" else f"{settings.engine}:{settings.voice}"
    return {"status": status, "source": source, "path": path, "duration_s": wav_duration(path)}
