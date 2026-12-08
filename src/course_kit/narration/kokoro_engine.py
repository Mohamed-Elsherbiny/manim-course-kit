"""Kokoro-82M speech engine for offline narration (authoring only).

Torch, Kokoro and misaki are imported lazily, so importing this module is cheap. The model
weights, model config, voice tensor and the spaCy tagger used by misaki's G2P are downloaded
once by :func:`download_assets` (pinned to a Hugging Face revision / release URL and verified by
SHA-256). :class:`KokoroEngine` then loads everything from local files with the Hugging Face Hub
forced offline, so synthesis never touches the network.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import shutil
import urllib.request
import warnings
import zipfile
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from course_kit.narration.tts import ChunkAudio, TTSSettings
from course_kit.registry import project_root

# Point several courses at one downloaded copy of the model instead of one per course.
MODEL_DIR_ENV = "COURSE_TTS_MODEL_DIR"
SAMPLE_RATE = 24_000
# English misaki G2P has a lexicon plus an espeak-ng fallback; other languages use espeak-ng directly.
LEXICON_LANGS = {"a", "b"}


def shared_model_dir() -> Path:
    """Per-user model folder shared by every course on this machine."""
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "course-kit" / "models" / "kokoro-82m"


def model_dir(root: Path | None = None) -> Path:
    """``$COURSE_TTS_MODEL_DIR``, else the course's own ``models/kokoro-82m`` if it exists, else the shared folder."""
    env = os.environ.get(MODEL_DIR_ENV)
    if env:
        return Path(env).resolve()
    try:
        local = (root or project_root()) / "models" / "kokoro-82m"
    except FileNotFoundError:
        return shared_model_dir()
    return local if local.is_dir() else shared_model_dir()


def asset_files(settings: TTSSettings) -> dict[str, str]:
    """Hugging Face repository file name -> expected SHA-256."""
    return {
        "config.json": settings.config_sha256,
        settings.weights_file: settings.weights_sha256,
        f"voices/{settings.voice}.pt": settings.voice_sha256,
    }


def spacy_wheel(settings: TTSSettings, directory: Path) -> Path:
    return directory / "spacy" / settings.spacy_wheel_url.rsplit("/", 1)[1]


def spacy_model_path(settings: TTSSettings, directory: Path) -> Path:
    name = f"{settings.spacy_model}-{settings.spacy_model_version}"
    return directory / "spacy" / name


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def verify_assets(settings: TTSSettings, directory: Path | None = None) -> list[str]:
    directory = directory or model_dir()
    expected = {directory / n: sha for n, sha in asset_files(settings).items()}
    if settings.spacy_model:
        expected[spacy_wheel(settings, directory)] = settings.spacy_wheel_sha256
    problems = []
    for path, sha in expected.items():
        if not path.exists():
            problems.append(f"missing {path}")
        elif file_sha256(path) != sha:
            problems.append(f"SHA-256 mismatch for {path}")
    if settings.spacy_model and not (spacy_model_path(settings, directory) / "config.cfg").exists():
        problems.append(f"missing {spacy_model_path(settings, directory)}")
    return problems


def _use_system_certificates() -> None:
    """Trust the operating-system certificate store (needed behind TLS-inspecting proxies)."""
    try:
        import truststore

        truststore.inject_into_ssl()
    except ImportError:
        pass


def _install_spacy_model(settings: TTSSettings, directory: Path) -> None:
    wheel = spacy_wheel(settings, directory)
    if not wheel.exists() or file_sha256(wheel) != settings.spacy_wheel_sha256:
        wheel.parent.mkdir(parents=True, exist_ok=True)
        tmp = wheel.with_suffix(".part")
        with urllib.request.urlopen(settings.spacy_wheel_url, timeout=120) as r, tmp.open("wb") as f:
            shutil.copyfileobj(r, f)
        tmp.replace(wheel)
    target = spacy_model_path(settings, directory)
    if (target / "config.cfg").exists():
        return
    prefix = f"{settings.spacy_model}/{target.name}/"
    with zipfile.ZipFile(wheel) as z:
        for member in z.namelist():
            if member.startswith(prefix) and not member.endswith("/"):
                out = target / member[len(prefix) :]
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(z.read(member))


def download_assets(settings: TTSSettings, directory: Path | None = None) -> dict:
    """Download the pinned model files, voice and spaCy tagger once; verify and record them."""
    directory = directory or model_dir()
    directory.mkdir(parents=True, exist_ok=True)
    if verify_assets(settings, directory):
        _use_system_certificates()
        from huggingface_hub import hf_hub_download

        for name, sha in asset_files(settings).items():
            path = directory / name
            if not path.exists() or file_sha256(path) != sha:
                hf_hub_download(settings.repo_id, name, revision=settings.revision, local_dir=directory)
        if settings.spacy_model:
            _install_spacy_model(settings, directory)
    problems = verify_assets(settings, directory)
    if problems:
        raise RuntimeError("; ".join(problems))
    files = [directory / n for n in asset_files(settings)]
    if settings.spacy_model:
        files.append(spacy_wheel(settings, directory))
    record = {
        "repo_id": settings.repo_id,
        "revision": settings.revision,
        "spacy_wheel_url": settings.spacy_wheel_url,
        "files": {
            p.relative_to(directory).as_posix(): {"sha256": file_sha256(p), "bytes": p.stat().st_size} for p in files
        },
    }
    (directory / "assets.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    return record


def check_package_versions(settings: TTSSettings) -> list[str]:
    problems = []
    for pkg, expected in settings.package_versions.items():
        try:
            found = importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:
            found = None
        if found != expected:
            problems.append(f"{pkg} {found or 'not installed'} != {expected} (run: uv sync --group narration)")
    return problems


def select_device(requested: str = "auto") -> str:
    """``auto`` uses CUDA when a usable GPU is present and the CPU otherwise."""
    import torch

    if requested == "auto":
        if torch.cuda.is_available():
            try:
                torch.zeros(1, device="cuda")
                return "cuda"
            except RuntimeError:
                return "cpu"
        return "cpu"
    if requested == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA requested but no usable CUDA device is available")
    return requested


@contextmanager
def _local_spacy_model(name: str, path: Path):
    """Make misaki load its spaCy tagger from ``path`` instead of pip-installing it by name."""
    import spacy

    is_package, load = spacy.util.is_package, spacy.load
    spacy.util.is_package = lambda n: n == name or is_package(n)
    spacy.load = lambda n, *a, **kw: load(path if n == name else n, *a, **kw)
    try:
        yield
    finally:
        spacy.util.is_package, spacy.load = is_package, load


def _rating(token) -> int | None:
    """misaki rates lexicon hits 2-5 and espeak-ng fallback guesses 1 (stored in one of two places)."""
    rating = getattr(token, "rating", None)
    if rating is None and getattr(token, "_", None) is not None:
        rating = token._.get("rating")
    return rating if isinstance(rating, int) else None


class KokoroEngine:
    """Synthesize text chunks with one fixed Kokoro model, voice and speed."""

    sample_rate = SAMPLE_RATE

    def __init__(self, settings: TTSSettings, device: str = "auto", directory: Path | None = None):
        directory = directory or model_dir()
        problems = check_package_versions(settings) + verify_assets(settings, directory)
        if problems:
            raise RuntimeError("Kokoro setup incomplete: " + "; ".join(problems) + " (run: course-kit narrate setup)")
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        warnings.filterwarnings("ignore", message="dropout option adds dropout", category=UserWarning)
        warnings.filterwarnings("ignore", message=".*weight_norm.* is deprecated", category=FutureWarning)
        import torch
        from kokoro import KModel, KPipeline
        from loguru import logger

        logger.disable("kokoro")
        self.settings = settings
        self.device = select_device(device)
        self._torch = torch
        model = KModel(
            repo_id=settings.repo_id,
            config=str(directory / "config.json"),
            model=str(directory / settings.weights_file),
        )
        self.model = model.to(self.device).eval()
        if settings.spacy_model:
            with _local_spacy_model(settings.spacy_model, spacy_model_path(settings, directory)):
                self.pipeline = KPipeline(lang_code=settings.lang_code, repo_id=settings.repo_id, model=self.model)
        else:
            self.pipeline = KPipeline(lang_code=settings.lang_code, repo_id=settings.repo_id, model=self.model)
        if settings.lang_code in LEXICON_LANGS and getattr(self.pipeline.g2p, "fallback", None) is None:
            raise RuntimeError("espeak-ng fallback unavailable: out-of-dictionary words would be skipped")
        self.voice_path = str(directory / "voices" / f"{settings.voice}.pt")

    @property
    def description(self) -> str:
        name = self._torch.cuda.get_device_name(0) if self.device == "cuda" else "CPU"
        return f"Kokoro {self.settings.model_label} voice {self.settings.voice} on {self.device} ({name})"

    def synthesize(self, text: str) -> ChunkAudio:
        torch = self._torch
        torch.manual_seed(self.settings.seed)
        audio, phonemes, fallback = [], [], []
        with torch.inference_mode():
            for result in self.pipeline(text, voice=self.voice_path, speed=self.settings.speed, split_pattern=None):
                if result.audio is None:
                    continue
                audio.append(result.audio.detach().cpu().numpy().astype(np.float32))
                phonemes.append(result.phonemes)
                fallback += [t.text for t in result.tokens or () if _rating(t) == 1]
        if not audio:
            raise RuntimeError(f"Kokoro produced no audio for: {text!r}")
        return ChunkAudio(np.concatenate(audio), " ".join(phonemes), tuple(fallback))
