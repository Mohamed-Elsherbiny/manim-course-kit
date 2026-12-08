"""Narration synthesis pipeline checks (no speech model needed: a fake engine stands in for Kokoro)."""

from __future__ import annotations

import copy
import dataclasses
from pathlib import Path

import numpy as np
import pytest

from course_kit.narration import tts
from course_kit.registry import load_part

FIXTURE = Path(__file__).resolve().parent / "fixture_course"
SETTINGS = tts.TTSSettings.load(FIXTURE)


class FakeEngine:
    """Deterministic tone bursts whose length follows the text, counting calls."""

    sample_rate = SETTINGS.sample_rate
    device = "cpu"

    def __init__(self):
        self.calls: list[str] = []

    def synthesize(self, text: str) -> tts.ChunkAudio:
        self.calls.append(text)
        n = int(0.05 * len(text) * self.sample_rate)
        t = np.arange(n) / self.sample_rate
        audio = 0.3 * np.sin(2 * np.pi * 220 * t).astype(np.float32)
        silence = np.zeros(int(0.2 * self.sample_rate), dtype=np.float32)
        return tts.ChunkAudio(np.concatenate([silence, audio, silence]), "fake")


def _settings(**speech) -> tts.TTSSettings:
    data = copy.deepcopy(SETTINGS.data)
    data["speech"].update(speech)
    return tts.TTSSettings(data, SETTINGS.path)


def _segment(tmp_path, cue: str, text: str, settings=SETTINGS) -> tts.SpeechSegment:
    return tts.SpeechSegment(
        part_id="demo",
        chapter_id="S99",
        cue=cue,
        beat="beat",
        display_text=text,
        spoken_text=text,
        key=tts.segment_key(text, settings),
        audio_path=tmp_path / "audio" / f"S99_{cue}.wav",
    )


def _sync(segments, settings, cache, engine, **kw):
    return {r.segment.cue: r.action for r in tts.generate_segments(segments, settings, cache, lambda: engine, **kw)}


def test_pronunciation_rules_are_single_pass_and_cue_specific():
    lex = tts.Lexicon.from_dict(
        {
            "rules": [
                {"match": "ARX", "say": "A R X"},
                {"match": "ARX model", "say": "ARX-model"},
                {"match": r"(?<![\w.])([A-Za-z])\.(?=\s|$)", "say": r"\1 .", "regex": True},
            ],
            "cues": {"p/S06/c02": [{"match": "a plus", "say": "[a](/ˈA/) plus"}]},
        }
    )
    assert lex.apply("An ARX model.", "x")[0] == "An ARX-model."  # longer phrase wins, no re-substitution
    assert lex.apply("over c. By e.g. this", "x")[0] == "over c . By e.g. this"
    assert lex.apply("time: a plus b", "p/S06/c02")[0] == "time: [a](/ˈA/) plus b"
    assert lex.apply("time: a plus b", "p/S06/c03")[0] == "time: a plus b"


def test_course_segments_keep_captions_and_reject_markup(course_root):
    lexicon = tts.Lexicon.load(course_root)
    d01, d02 = load_part("demo").chapters
    seg = tts.chapter_segments(d01, SETTINGS, lexicon)[1]
    assert seg.display_text.endswith("An ODE comes later.") and seg.spoken_text.endswith("An O D E comes later.")
    assert seg.audio_path == d01.audio_path("c02") and seg.cue_id == "demo/D01/c02"
    assert "taw" in tts.chapter_segments(d02, SETTINGS, lexicon)[0].spoken_text
    bad = dataclasses.replace(d02.narration[0], cue="c09", text="Then y = K u.")
    with pytest.raises(ValueError, match="markup or an equation"):
        tts.chapter_segments(dataclasses.replace(d02, narration=(bad,)), SETTINGS, lexicon)


def test_transient_peaks_do_not_lower_cue_loudness():
    sr = SETTINGS.sample_rate
    t = np.arange(3 * sr) / sr
    speech = (0.1 * np.sin(2 * np.pi * 180 * t)).astype(np.float32)
    speech[sr : sr + 24] = 0.9  # a 1 ms plosive-like click
    m = tts.audio_metrics(tts.finish_audio([speech], SETTINGS), sr)
    assert m["active_rms_dbfs"] == pytest.approx(SETTINGS.target_rms_dbfs, abs=0.3)
    assert m["peak_dbfs"] <= SETTINGS.peak_ceiling_dbfs + 1e-3 and m["clipped_samples"] == 0


def test_cache_key_covers_text_and_generation_settings_but_not_documentation():
    base = tts.segment_key("Hello.", SETTINGS)
    assert tts.segment_key("Hello!", SETTINGS) != base
    assert tts.segment_key("Hello.", _settings(speed=1.0)) != base
    voice = copy.deepcopy(SETTINGS.data)
    voice["voice"]["name"] = "af_bella"
    assert tts.segment_key("Hello.", tts.TTSSettings(voice, SETTINGS.path)) != base
    docs = copy.deepcopy(SETTINGS.data)
    docs["speech"]["description"] = "edited wording"
    assert tts.segment_key("Hello.", tts.TTSSettings(docs, SETTINGS.path)) == base


def test_only_changed_segments_are_regenerated(tmp_path):
    cache, engine = tts.AudioCache(tmp_path / "cache"), FakeEngine()
    segs = [_segment(tmp_path, "c01", "First cue."), _segment(tmp_path, "c02", "Second cue, a little longer.")]
    assert _sync(segs, SETTINGS, cache, engine) == {"c01": "generated", "c02": "generated"}
    assert _sync(segs, SETTINGS, cache, engine) == {"c01": "current", "c02": "current"}
    assert len(engine.calls) == 2

    manifest = tts.load_manifest(tts.manifest_path(tmp_path / "audio"))
    entry = manifest["segments"]["S99_c02"]
    assert entry["duration_s"] == pytest.approx(tts.wav_duration(segs[1].audio_path), abs=1e-3)
    assert entry["display_text"] == segs[1].display_text and entry["voice"] == SETTINGS.voice

    edited = [segs[0], _segment(tmp_path, "c02", "Second cue, now edited.")]
    assert tts.segment_status(edited[1], manifest) == "stale"
    assert _sync(edited, SETTINGS, cache, engine) == {"c01": "current", "c02": "generated"}
    assert engine.calls[-1] == "Second cue, now edited."

    assert _sync(segs, SETTINGS, cache, engine) == {"c01": "current", "c02": "restored"}  # reverted: from cache
    assert len(engine.calls) == 3

    slower = _settings(speed=0.8)
    resegs = [_segment(tmp_path, s.cue, s.display_text, slower) for s in segs]
    assert _sync(resegs, slower, cache, engine, dry_run=True) == {"c01": "would-generate", "c02": "would-generate"}


def test_instructor_recordings_are_kept(tmp_path):
    seg = _segment(tmp_path, "c01", "Recorded by a person.")
    tts.write_wav(seg.audio_path, np.full(4800, 0.1, dtype=np.float32), SETTINGS.sample_rate)
    engine = FakeEngine()
    assert _sync([seg], SETTINGS, tts.AudioCache(tmp_path / "cache"), engine) == {"c01": "recording"}
    assert engine.calls == [] and tts.wav_duration(seg.audio_path) == pytest.approx(0.2)


def test_long_cues_are_chunked_between_sentences_and_levelled():
    text = " ".join(f"Sentence number {i} has a few words in it." for i in range(12))
    chunks = tts.split_for_synthesis(text, SETTINGS.max_chunk_chars)
    assert len(chunks) > 1 and " ".join(chunks) == text
    assert all(len(c) <= SETTINGS.max_chunk_chars and c.endswith(".") for c in chunks)

    audio, info = tts.render_segment(text, SETTINGS, FakeEngine())
    m = tts.audio_metrics(audio, SETTINGS.sample_rate)
    assert len(info) == len(chunks) and m["clipped_samples"] == 0
    assert m["active_rms_dbfs"] == pytest.approx(SETTINGS.target_rms_dbfs, abs=0.5)
    assert m["peak_dbfs"] <= SETTINGS.peak_ceiling_dbfs + 0.01
    assert m["lead_silence_s"] == pytest.approx(SETTINGS.lead_silence_s, abs=0.011)
    assert m["longest_pause_s"] == pytest.approx(SETTINGS.chunk_pause_s, abs=0.011)


def test_espeak_voices_need_no_spacy_assets(tmp_path):
    from course_kit.narration import kokoro_engine as ke

    data = copy.deepcopy(SETTINGS.data)
    data.pop("g2p")
    data["voice"] = {"name": "ff_siwis", "lang_code": "f", "sha256": "0" * 64}
    french = tts.TTSSettings(data, SETTINGS.path)
    assert french.spacy_model is None
    problems = ke.verify_assets(french, tmp_path)
    assert problems and not any("spacy" in p for p in problems)
    assert any("ff_siwis.pt" in p for p in problems)


def test_model_dir_prefers_env_then_course_folder_then_shared(tmp_path, monkeypatch):
    from course_kit.narration import kokoro_engine as ke

    monkeypatch.delenv(ke.MODEL_DIR_ENV, raising=False)
    assert ke.model_dir(tmp_path) == ke.shared_model_dir()
    (tmp_path / "models" / "kokoro-82m").mkdir(parents=True)
    assert ke.model_dir(tmp_path) == tmp_path / "models" / "kokoro-82m"
    monkeypatch.setenv(ke.MODEL_DIR_ENV, str(tmp_path / "elsewhere"))
    assert ke.model_dir(tmp_path) == (tmp_path / "elsewhere").resolve()
