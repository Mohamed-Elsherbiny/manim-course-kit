"""Read-only authoring services (course_kit.authoring) on copies of the fixture course."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from course_kit import cli, registry
from course_kit.authoring import (
    INFERRED,
    PRESENCE,
    VERIFIED,
    CourseContentError,
    NotACourseError,
    inspect_course,
    inspect_lesson,
    inspect_project,
    list_artifacts,
    list_lessons,
    validate_project,
)
from course_kit.narration import tts
from course_kit.scripts_md import chapter_script
from course_kit.video.package import build_vtt

FIXTURE = Path(__file__).resolve().parent / "fixture_course"
SCENES = "class FirstChapter(NarratedScene):\n    pass\n\n\nclass SecondChapter(NarratedScene):\n    pass\n"


def _course(tmp_path: Path, name: str = "course") -> Path:
    root = tmp_path / name
    shutil.copytree(FIXTURE, root)
    (root / "animations").mkdir()
    (root / "animations" / "demo.py").write_text(SCENES, encoding="utf-8")
    return root


def _edit(path: Path, change) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data), encoding="utf-8")


def _chapter(root: Path, chapter_id: str):
    course = registry._read_course(str(root))
    return registry._read_part("demo", str(root), course).chapter(chapter_id)


class _ToneEngine:
    device = "cpu"

    def __init__(self, sample_rate: int):
        self.sample_rate = sample_rate

    def synthesize(self, text: str):
        return tts.ChunkAudio(np.full(int(0.02 * len(text) * self.sample_rate), 0.2, dtype=np.float32), "fake")


def _media(root: Path) -> None:
    """D01 as after narrate generate (c01 synthesized, c02 recorded), scripts and render + package."""
    settings, lexicon = tts.TTSSettings.load(root), tts.Lexicon.load(root)
    d01 = _chapter(root, "D01")
    for chapter_id in ("D01", "D02"):
        ch = _chapter(root, chapter_id)
        ch.transcript_path.write_text(chapter_script(ch), encoding="utf-8", newline="\n")
    c01 = [s for s in tts.chapter_segments(d01, settings, lexicon) if s.cue == "c01"]
    engine = _ToneEngine(settings.sample_rate)
    tts.generate_segments(c01, settings, tts.AudioCache(root / "build" / "tts_cache"), lambda: engine, log=lambda _: 0)
    tts.write_wav(d01.audio_path("c02"), np.zeros(2400, dtype=np.float32), settings.sample_rate)
    cues = [
        {"cue": c.cue, "beat": c.beat, "start": 2.0 * i, "end": 2.0 * (i + 1), "text": c.text, "audio": True}
        | {"audio_source": "x", "audio_duration_s": round(tts.wav_duration(d01.audio_path(c.cue)), 3)}
        for i, c in enumerate(d01.narration)
    ]
    timing = {"chapter_id": "D01", "part_id": "demo", "scene_class": "FirstChapter", "duration": 4.0}
    timing |= {"narrated": True, "audio_sources": ["x"], "experiments": {}, "cues": cues, "quality": "draft"}
    d01.video_path.parent.mkdir(parents=True)
    d01.video_path.write_bytes(b"\x00\x00\x00\x18ftypisom")
    d01.caption_path.parent.mkdir(parents=True)
    d01.caption_path.write_text(build_vtt(cues), encoding="utf-8", newline="\n")
    d01.timing_path.write_text(json.dumps(timing), encoding="utf-8")


def _tree(root: Path) -> dict[str, tuple]:
    """Every file and folder under ``root`` with its size, modification time and content hash."""
    tree = {}
    for p in sorted(root.rglob("*")):
        st = p.stat()
        digest = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "dir"
        tree[p.relative_to(root).as_posix()] = (st.st_size if p.is_file() else 0, st.st_mtime_ns, digest)
    return tree


def test_inspection_exposes_phase1_metadata_and_legacy_defaults(tmp_path):
    root = _course(tmp_path)
    (root / ".git").mkdir()
    (root / "sources").mkdir()
    (root / "sources" / "notes.md").write_text("notes", encoding="utf-8")
    (root / "pyproject.toml").write_text('[tool.uv.sources]\ncourse-kit = { path = "../engine" }\n', encoding="utf-8")
    meta = {"sources": ["sources/notes.md", "../outside.md", "sources/gone.md"], "prerequisites": ["D01"]}
    _edit(root / "content" / "demo" / "lesson.json", lambda d: d["chapters"][1].update(meta, experiments=["E1|fit"]))

    project = inspect_project(root)
    assert (project.root, project.course_id, project.parts, project.git_root) == (
        root,
        "demo",
        {"demo": "Demo part"},
        root,
    )
    assert (project.language, project.schema_version) == ("en", 1)
    env = project.environment
    assert (env.pyproject, env.lock, env.animations, env.sources, env.outline) == (True, False, True, True, False)
    assert env.engine_source == {"path": "../engine"} and env.engine_path == tmp_path / "engine"
    assert not env.engine_path_exists
    (root / "pyproject.toml").write_text(
        '[tool.uv.sources]\nmanim-course-kit = { path = "../kit" }\n', encoding="utf-8"
    )
    assert inspect_project(root).environment.engine_source == {"path": "../kit"}

    course = inspect_course(root)
    assert {"language", "runtime_modules", "schema_version"} <= set(course.defaulted)
    assert "title" not in course.defaulted and course.page_title == "Demo Course"
    (part,) = course.parts
    assert (part.strategy, part.defaulted, part.chapter_ids, part.error) == ("pwer", ("strategy",), ("D01", "D02"), "")

    lessons = list_lessons(root)
    assert [(s.chapter_id, s.position, s.index_in_part, s.cues) for s in lessons] == [
        ("D01", 1, 1, 2),
        ("D02", 2, 2, 2),
    ]
    d01, d02 = inspect_lesson(root, "D01"), inspect_lesson(root, "D02")
    assert (d01.sources, d01.prerequisites, d01.experiments) == ((), (), ())
    assert d01.defaulted == ("sources", "prerequisites", "experiments")
    assert (
        d01.equations == ("y = K u",) and d01.paths.timing == root / "assets" / "captions" / "demo" / "D01_timing.json"
    )
    assert [(s.ref, s.exists, bool(s.problem)) for s in d02.sources] == [
        ("sources/notes.md", True, False),
        ("../outside.md", False, True),
        ("sources/gone.md", False, False),
    ]
    assert d02.sources[0].path == (root / "sources" / "notes.md").resolve()
    assert (d02.prerequisites, d02.experiments) == (("D01",), ("E1|fit",))
    with pytest.raises(KeyError):
        inspect_lesson(root, "D99")


def test_entry_points_need_a_course_root_and_report_unloadable_content(tmp_path):
    for entry in (inspect_project, inspect_course, list_lessons, list_artifacts, validate_project):
        with pytest.raises(NotACourseError):
            entry(tmp_path)
        with pytest.raises(TypeError):
            entry(None)
    root = _course(tmp_path)
    (root / "content" / "demo" / "narration" / "D02.json").write_text("{", encoding="utf-8")
    (part,) = inspect_course(root).parts
    assert part.error.startswith("content/demo: cannot be loaded (JSONDecodeError")
    with pytest.raises(CourseContentError) as exc:
        list_lessons(root)
    assert exc.value.file == "content/demo"
    assert validate_project(root).diagnostics[0].file == "content/demo"


def test_two_courses_in_one_process_from_outside_either_read_fresh(tmp_path, monkeypatch):
    a, b = _course(tmp_path, "a"), _course(tmp_path, "b")
    _edit(b / "content" / "course.json", lambda d: d.update(title="Course B", language="fr"))
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    monkeypatch.setenv("COURSE_ROOT", str(tmp_path / "missing"))
    registry.cache_clear()

    assert [inspect_course(r).title for r in (a, b, a)] == ["Demo Course", "Course B", "Demo Course"]
    assert [inspect_project(r).language for r in (a, b)] == ["en", "fr"]
    assert [validate_project(r).root for r in (a, b)] == [a, b]
    assert list_artifacts(a).root == a and list_lessons(b)[0].part_id == "demo"
    assert inspect_project("../b").root == b  # an explicit relative root is relative to the working folder

    _edit(a / "content" / "demo" / "lesson.json", lambda d: d["chapters"][0].update(title="Renamed"))
    assert inspect_lesson(a, "D01").title == "Renamed" and inspect_lesson(b, "D01").title == "First Chapter"
    registry.cache_clear()
    for call in (list_lessons, inspect_course, list_artifacts, inspect_project):
        call(a)
    assert registry._load_course.cache_info().currsize == registry._load_part.cache_info().currsize == 0


def test_artifact_status_distinguishes_verified_inferred_and_presence_evidence(tmp_path):
    root = _course(tmp_path)
    report = list_artifacts(root)
    assert report.counts() == {k: {"missing": 2} for k in ("script", "timing", "captions", "video")} | {
        "audio": {"missing": 4}
    }

    _media(root)
    d01, d02 = list_artifacts(root).chapter("D01"), list_artifacts(root).chapter("D02")
    status = {a.kind + a.cue: (a.status, a.evidence) for a in d01.items}
    assert status == {
        "script": ("current", VERIFIED),
        "timing": ("current", VERIFIED),
        "captions": ("current", VERIFIED),
        "video": ("present", PRESENCE),
        "audioc01": ("current", VERIFIED),
        "audioc02": ("recording", PRESENCE),
    }
    assert d01.quality == "draft"
    assert [(a.kind, a.status) for a in d02.items if a.kind != "script"] == [
        ("timing", "missing"),
        ("captions", "missing"),
        ("video", "missing"),
        ("audio", "missing"),
        ("audio", "missing"),
    ]

    caption = _chapter(root, "D01").caption_path
    caption.write_text(caption.read_text(encoding="utf-8").replace("first", "1st"), encoding="utf-8")
    d01 = list_artifacts(root).chapter("D01")
    assert (d01.captions.status, d01.captions.evidence, d01.video.status) == ("stale", VERIFIED, "present")
    rebuilt = build_vtt(json.loads(_chapter(root, "D01").timing_path.read_text(encoding="utf-8"))["cues"])
    caption.write_text(rebuilt, encoding="utf-8", newline="\n")

    narration = root / "content" / "demo" / "narration" / "D01.json"
    _edit(narration, lambda d: d["segments"][0].update(text="Welcome to the edited fixture chapter."))
    d01 = list_artifacts(root).chapter("D01")
    assert (d01.script.status, d01.timing.status, d01.audio[0].status) == ("stale", "stale", "stale")
    assert "c01: narration text changed" in d01.timing.detail
    assert (d01.captions.status, d01.captions.evidence) == ("stale", INFERRED)
    assert (d01.video.status, d01.video.evidence) == ("stale", INFERRED)

    _chapter(root, "D01").timing_path.write_text("[]", encoding="utf-8")
    d01 = list_artifacts(root).chapter("D01")
    assert (d01.timing.status, d01.captions.status, d01.video.status) == ("invalid", "present", "present")
    _chapter(root, "D01").timing_path.unlink()
    d01 = list_artifacts(root).chapter("D01")
    assert (d01.timing.status, d01.captions.status, d01.captions.evidence) == ("missing", "present", PRESENCE)


def test_timing_is_stale_when_cue_audio_changed_after_the_render(tmp_path):
    root = _course(tmp_path)
    _media(root)
    d01 = _chapter(root, "D01")
    tts.write_wav(d01.audio_path("c02"), np.zeros(4800, dtype=np.float32), 24000)
    timing = list_artifacts(root).chapter("D01").timing
    assert timing.status == "stale" and "cue c02: rendered with 0.1 s of audio, now 0.200 s" in timing.detail
    d01.audio_path("c02").unlink()
    assert (
        "cue c02: rendered with audio=True, audio now is missing" in list_artifacts(root).chapter("D01").timing.detail
    )


def test_validate_project_reports_the_command_problems_with_their_location(tmp_path, monkeypatch, capsys):
    root = _course(tmp_path)
    report = validate_project(root)
    assert report.ok and report.lines() == ["content OK"]

    (root / "animations" / "demo.py").write_text(SCENES.split("\n\n\n")[1], encoding="utf-8")

    def break_lesson(lesson: dict) -> None:
        lesson["strategy"] = "other"
        lesson["chapters"][1]["prerequisites"] = ["D02"]

    _edit(root / "content" / "demo" / "lesson.json", break_lesson)
    report = validate_project(root)
    monkeypatch.setenv("COURSE_ROOT", str(root))
    assert cli.main(["validate"]) == 1
    assert report.lines() == capsys.readouterr().out.splitlines()
    where = {(d.file, d.part_id, d.chapter_id, d.field) for d in report.diagnostics}
    assert where == {
        ("content/demo/lesson.json", "demo", "", "strategy"),
        ("animations/demo.py", "demo", "D01", "scene_class"),
        ("content/demo/lesson.json", "demo", "D02", "prerequisites"),
    }
    assert {d.severity for d in report.diagnostics} == {"error"}


def test_inspection_and_validation_change_no_file(tmp_path):
    root = _course(tmp_path)
    _media(root)
    _edit(root / "content" / "demo" / "narration" / "D01.json", lambda d: d["segments"][0].update(text="Changed."))
    before = _tree(root)
    for call in (inspect_project, inspect_course, list_lessons, list_artifacts, validate_project):
        call(root)
    inspect_lesson(root, "D01")
    assert _tree(root) == before
