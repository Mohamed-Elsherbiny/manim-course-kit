"""Backward-compatibility contract with existing courses (see docs/COMPATIBILITY_CONTRACT.md).

These tests pin what courses already depend on: public import paths, documented command lines,
legacy (minimal) content files, the scene-facing audio status, packaged-media files read by the
app and the import boundaries of the learner app. They use only the fixture course.
"""

from __future__ import annotations

import ast
import dataclasses
import json
import shlex
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

import course_kit
from course_kit import cli, content_schema
from course_kit.registry import ChapterSpec, CourseSpec, PartSpec, cache_clear, load_course, load_part

SRC = Path(course_kit.__file__).resolve().parent

# Names that courses import or that the README documents. Additions are fine; removals break courses.
PUBLIC_NAMES = {
    "content_schema": "SCHEMA_VERSION SUPPORTED_SCHEMA_VERSIONS DEFAULT_STRATEGY STRATEGIES SOURCES_DIR LEVELS KINDS "
    "Field FIELDS fields check_type markdown_table resolve_source Step Strategy STRATEGY_SPECS strategy "
    "needed_by strategy_table SHAPES DEFAULT_MASTERY_THRESHOLD resolve_exercise_data EXERCISE_DATA_DIR "
    "EXERCISE_DATA_LIMIT DEFAULT_PYODIDE_URL",
    "exercises": "RUNNER check_names data_files run check notebook notebook_text CheckResult RunResult ExerciseCheck",
    "exercises_cli": "cmd_check cmd_notebooks add_parsers",
    "ui/code_runner/__init__": "code_runner",
    "registry": "ROOT_ENV COURSE_FILE WORDS_PER_SECOND CUE_PAD project_root CourseSpec load_course available_parts "
    "parts_if_in_course NarrationCue ChapterSpec PartSpec load_part cache_clear",
    "validate": "validate_course validate_outline cmd_validate add_parsers Problem course_problems",
    "authoring/__init__": "inspect_project inspect_course list_lessons inspect_lesson list_artifacts validate_project "
    "course_root ProjectInfo EnvironmentHints CourseInfo PartInfo LessonSummary LessonInfo LessonPaths CueInfo "
    "SourceInfo ArtifactReport ChapterArtifacts ArtifactStatus ValidationReport Diagnostic NotACourseError "
    "CourseContentError VERIFIED INFERRED PRESENCE preview_cue_text apply_proposal CueTextProposal ArtifactImpact "
    "AppliedProposal ProposalTargetError ProposalRejected StaleProposalError ProposalWriteError BASIS_TEXT "
    "BASIS_AUDIO BASIS_TIMING BASIS_RENDER preview_field_edit FieldTarget FieldProposal EDITABLE plan_build "
    "get_build_status BuildPlan BuildAction ChapterBuild BuildStatus",
    "video/inputs": "INPUTS_FORMAT render_inputs changed_inputs",
    "media_cli": "cmd_media_plan cmd_media_update add_parsers",
    "studio/launch": "cmd_studio add_parsers studio_command studio_environment COURSES_ENV EDIT_ENV DEFAULT_PORT APP",
    "scripts_md": "chapter_script write_scripts",
    "cli": "main build_parser cmd_scripts",
    "tools/__init__": "list_tools describe_tool invoke_tool load_declarations TOOLS_FILE Param ToolSpec ToolCatalog "
    "ToolResult UnknownToolError OK PROBLEMS INVALID_ARGUMENTS ERROR EFFECTS READ_ONLY",
    "tools_cli": "cmd_tools_list cmd_tools_describe cmd_tools_run add_parsers",
    "jobs_cli": "cmd_list cmd_show cmd_log cmd_cancel cmd_resume add_parsers follow",
    "orchestration/__init__": "plan_tools plan_operation check_plan content_basis submit_job job_status job_plan "
    "list_jobs active_job read_log cancel_job resume_job wait_job prune_jobs APPROVALS ExecutionPlan PlanStep "
    "Limits Job StepRecord PlanError ApprovalError JobError JOBS_DIR LOCK_FILE STUDIO_DIR",
    "orchestration/changes": "ChangeSet FileChange AppliedChangeSet ChangeSetWriteError collect_changes "
    "apply_changeset load_changeset PROTECTED",
    "orchestration/assistant": "apply_job_changes discard_job_changes job_changeset review_decision",
    "narration/tts": "SETTINGS_FILE LEXICON_FILE MANIFEST_NAME CACHE_DIR KEY_FORMAT TTSSettings PronunciationRule "
    "Lexicon SpeechSegment segment_key chapter_segments split_for_synthesis write_wav read_wav wav_duration "
    "trim_silence finish_audio limit_peaks audio_metrics ChunkAudio SpeechEngine render_segment AudioCache "
    "ensure_cached manifest_path load_manifest save_manifest segment_status SyncResult generate_segments "
    "prune_manifest cue_audio_info",
    "narration/kokoro_engine": "MODEL_DIR_ENV shared_model_dir model_dir asset_files verify_assets download_assets "
    "check_package_versions select_device KokoroEngine",
    "video/scene": "BG FG MUTED PANEL SKY_BLUE ORANGE BLUISH_GREEN REDDISH_PURPLE YELLOW VERMILLION BLUE FONT "
    "CAPTION_SAFE_Y prose named_tex staircase curve step_curve markers axes_box legend NarratedScene",
    "video/package": "QUALITIES manim_output timing_file probe transcode build_vtt package_chapter extract_frames",
    "ui/app": "run progress_markdown nav_key media_timing video_seconds OVERVIEW CHECK INSTRUCTOR PROJECT ROLES "
    "has_project",
    "ui/steps": "RENDERERS ICONS visible heading choice_question written_response mastered_key",
    "ui/state": "init register keep_widget_state clear_prefix teacher_mode",
    "ui/i18n": "TEXTS LANGUAGES language table t",
    "ui/slides": "slide_deck player_html render_slides",
    "factory/agent": "FACTORY_DIR DENIED_TOOLS AgentResult Agent CopilotAgent ScriptedAgent ProcessAgent CommandAgent "
    "make_agent AGENTS split_command",
    "factory/pipeline": "STATE_FILE OUTLINE_FILE REPORT_FILE StepFailed State Media Settings Factory default_gate run "
    "STRATEGY_AUTO strategy_guide duration say EXERCISE_MODES exercise_guide",
    "factory/ingest": "SourceFile ingest find_brief write_digest",
    "factory/commands": "scaffold slugify guess_title template_source add_parsers",
}


def _top_level_names(path: Path) -> set[str]:
    """Module-level names, read with ``ast`` so optional stacks (Manim, torch) need not be installed."""
    names: set[str] = set()
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.FunctionDef | ast.ClassDef):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            names |= {t.id for t in node.targets if isinstance(t, ast.Name)}
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
        elif isinstance(node, ast.ImportFrom):
            names |= {a.asname or a.name for a in node.names}
    return names


@pytest.mark.parametrize("module", sorted(PUBLIC_NAMES))
def test_public_names_still_exist(module):
    missing = set(PUBLIC_NAMES[module].split()) - _top_level_names(SRC / f"{module}.py")
    assert not missing, f"course_kit.{module.replace('/', '.')} lost {sorted(missing)}"


def test_registry_specs_keep_their_fields_and_helpers():
    fields = {cls: {f.name for f in dataclasses.fields(cls)} for cls in (CourseSpec, PartSpec, ChapterSpec)}
    assert fields[CourseSpec] >= set(
        "course_id title page_title page_icon parts root attribution data_note runtime_modules "
        "narration_preview language".split()
    )
    assert fields[PartSpec] >= set(
        "part_id title short_title media_edition teaching_sequence chapters activities knowledge_check "
        "learning_outcomes glossary next_preview".split()
    )
    assert fields[ChapterSpec] >= set(
        "id part_id title scene_class objective activity_id target_duration_s video_path caption_path "
        "transcript_path timing_path narration equations labels prediction reflection completion_key".split()
    )
    for cls, attrs in ((PartSpec, "total_target_s chapter chapter_ids"), (ChapterSpec, "transcript_text word_count")):
        assert all(hasattr(cls, a) for a in attrs.split())
    assert hasattr(ChapterSpec, "audio_path")


# Every command line documented in README.md and the cli docstring, with the handler it reaches.
DOCUMENTED_COMMANDS = [
    ("check", "cmd_check"),
    ("validate", "cmd_validate"),
    ("scripts", "cmd_scripts"),
    ("scripts --part demo", "cmd_scripts"),
    ("narrate setup --device cpu", "cmd_setup"),
    ("narrate status --part demo --chapter D01", "cmd_status"),
    ("narrate lexicon", "cmd_lexicon"),
    ("narrate preview --part demo --cues D01/c01 D02/c02 --speed 0.9", "cmd_preview"),
    ("narrate generate --part demo --all --dry-run", "cmd_generate"),
    ("narrate generate --part demo --chapter D01 --cue c01 --force --overwrite-recordings", "cmd_generate"),
    ("render --part demo --chapter D01", "cmd_render"),
    ("render --part demo --all --quality final --no-package", "cmd_render"),
    ("package --part demo --chapter D01 --quality final", "cmd_package"),
    ("probe assets/video/demo/D01.mp4", "cmd_probe"),
    ("frames assets/video/demo/D01.mp4 5 30", "cmd_frames"),
    ("new materials my_course --lang fr --title T --parts-hint h --no-open", "cmd_new"),
    ("new materials my_course --strategy worked_examples", "cmd_new"),
    ("new materials my_course --strategy auto", "cmd_new"),
    ("new materials my_course --exercises never", "cmd_new"),
    ("build --exercises always", "cmd_build"),
    ("exercises check", "cmd_check"),
    ("exercises check --part demo --chapter D01", "cmd_check"),
    ("exercises notebooks --part demo --out nb --solutions", "cmd_notebooks"),
    ("new m --no-media --no-narration --no-review-frames --model x --agent-timeout 5 --max-fix-rounds 1", "cmd_new"),
    ("revise 'Shorter intro'", "cmd_revise"),
    ("revise --file feedback.md --course c --no-open", "cmd_revise"),
    ("build", "cmd_build"),
    ("build --limit 3 --quality final --open --course c", "cmd_build"),
    ("build --agent command --agent-command 'my-agent --message-file {prompt}' --model m", "cmd_build"),
    ("progress --course c", "cmd_progress"),
    ("tools list", "cmd_tools_list"),
    ("tools list --json", "cmd_tools_list"),
    ("tools describe validate --json", "cmd_tools_describe"),
    ("tools run narration_status --arg part=demo --arg chapters=D01 --json", "cmd_tools_run"),
    ("tools run write_scripts --arg part=demo --approve abc123 --detach", "cmd_tools_run"),
    ("jobs list --course c", "cmd_list"),
    ("jobs show 20261207-120000-abcdef", "cmd_show"),
    ("jobs log 20261207-120000-abcdef 01-write_scripts", "cmd_log"),
    ("jobs cancel 20261207-120000-abcdef", "cmd_cancel"),
    ("jobs resume 20261207-120000-abcdef --approve abc123 --detach", "cmd_resume"),
    ("media plan --part demo --chapter D01 --quality final --include-unverified --json", "cmd_media_plan"),
    ("media update --approve abc123 --detach", "cmd_media_update"),
    ("studio --course c --course d --edit --port 8601 --no-browser", "cmd_studio"),
]


@pytest.mark.usefixtures("course_root")
@pytest.mark.parametrize("line,handler", DOCUMENTED_COMMANDS, ids=[c for c, _ in DOCUMENTED_COMMANDS])
def test_documented_command_lines_still_parse(line, handler):
    args = cli.build_parser().parse_args(shlex.split(line))
    assert args.func.__name__ == handler


def _minimal_course(root: Path) -> None:
    """The smallest content accepted before any optional field existed, plus unknown future keys."""
    narration = root / "content" / "p1" / "narration"
    narration.mkdir(parents=True)
    course = {"course_id": "m", "title": "Minimal", "parts": {"p1": "Part one"}, "future_key": 1}
    chapter = {
        "id": "M01",
        "title": "Only chapter",
        "scene_class": "OnlyChapter",
        "objective": "Load.",
        "activity_id": "MA01",
        "target_duration_s": 20,
        "prediction": {"question": "Q?", "options": ["a", "b"], "feedback": "f"},
        "reflection": {"question": "R?", "options": ["a", "b"], "correct": 0, "explanation": "e"},
        "future_key": 1,
    }
    lesson = {
        "part_id": "p1",
        "title": "Part one",
        "short_title": "P1",
        "teaching_sequence": [],
        "chapters": [chapter],
        "activities": {"MA01": {"title": "A"}},
        "future_key": 1,
    }
    cues = {"chapter_id": "M01", "segments": [{"cue": "c01", "beat": "b", "text": "Hello."}], "future_key": 1}
    (root / "content" / "course.json").write_text(json.dumps(course), encoding="utf-8")
    (root / "content" / "p1" / "lesson.json").write_text(json.dumps(lesson), encoding="utf-8")
    (narration / "M01.json").write_text(json.dumps(cues), encoding="utf-8")


def test_minimal_legacy_content_loads_with_documented_defaults(tmp_path):
    _minimal_course(tmp_path)
    cache_clear()
    try:
        course = load_course(tmp_path)
        assert (course.page_title, course.page_icon, course.language) == ("Minimal", ":material/school:", "en")
        assert (course.attribution, course.data_note, course.runtime_modules, course.narration_preview) == (
            "",
            "",
            (),
            {},
        )
        part = load_part("p1", tmp_path)
        assert (part.media_edition, part.knowledge_check, part.learning_outcomes) == ("", {}, ())
        assert (part.glossary, part.next_preview) == ({}, "")
        ch = part.chapter("M01")
        assert (ch.equations, ch.labels, ch.target_duration_s) == ((), (), 20.0)
        assert ch.video_path == tmp_path / "assets" / "video" / "p1" / "M01.mp4"
        # Every optional field declared in course_kit.content_schema gets its declared default.
        specs = {"course": course, "part": part, "chapter": ch, "narration": ch}
        for f in content_schema.FIELDS:
            if f.required != "load" and f.level in specs and f.default is not None:
                value = getattr(specs[f.level], f.name)
                assert (list(value) if isinstance(value, tuple) else value) == f.default, f.name
    finally:
        cache_clear()


def test_package_version_has_a_single_source():
    import tomllib

    project = tomllib.loads((SRC.parents[1] / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert "version" not in project.get("dynamic", []) and course_kit.__version__ == project["version"]


def _add_scenes(course_root: Path) -> None:
    scenes = "class FirstChapter(NarratedScene):\n    pass\n\n\nclass SecondChapter(NarratedScene):\n    pass\n"
    (course_root / "animations").mkdir()
    (course_root / "animations" / "demo.py").write_text(scenes, encoding="utf-8")


def test_complete_fixture_course_validates_cleanly(course_root, capsys):
    _add_scenes(course_root)
    assert cli.main(["validate"]) == 0
    assert capsys.readouterr().out.strip().endswith("content OK")


class _ToneEngine:
    device = "cpu"

    def __init__(self, sample_rate: int):
        self.sample_rate = sample_rate

    def synthesize(self, text: str):
        from course_kit.narration import tts

        return tts.ChunkAudio(np.full(int(0.02 * len(text) * self.sample_rate), 0.2, dtype=np.float32), "fake")


def test_scene_audio_status_tracks_generated_recorded_missing_and_stale_cues(course_root):
    from course_kit.narration import tts

    settings, lexicon = tts.TTSSettings.load(course_root), tts.Lexicon.load(course_root)
    d01 = load_part("demo").chapter("D01")
    c01 = [s for s in tts.chapter_segments(d01, settings, lexicon) if s.cue == "c01"]
    engine = _ToneEngine(settings.sample_rate)
    tts.generate_segments(c01, settings, tts.AudioCache(course_root / "build" / "tts_cache"), lambda: engine)
    info = tts.cue_audio_info(d01, "c01", course_root)
    assert info["status"] == "current" and info["source"] == f"{settings.engine}:{settings.voice}"
    assert info["duration_s"] == pytest.approx(tts.wav_duration(d01.audio_path("c01")))
    assert tts.cue_audio_info(d01, "c02", course_root)["status"] == "missing"
    tts.write_wav(d01.audio_path("c02"), np.zeros(2400, dtype=np.float32), settings.sample_rate)
    assert tts.cue_audio_info(d01, "c02", course_root) | {"path": None} == {
        "status": "recording",
        "source": "recording",
        "path": None,
        "duration_s": pytest.approx(0.1),
    }

    path = course_root / "content" / "demo" / "narration" / "D01.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["segments"][0]["text"] = "Welcome to the edited fixture chapter."
    path.write_text(json.dumps(data), encoding="utf-8")
    cache_clear()
    assert tts.cue_audio_info(load_part("demo").chapter("D01"), "c01", course_root)["status"] == "stale"


def _package_media(course_root: Path, chapter: ChapterSpec) -> None:
    """Packaged-media files as ``course-kit render`` leaves them (the video bytes are not decoded)."""
    from course_kit.video.package import build_vtt

    cues = [
        {"cue": c.cue, "beat": c.beat, "start": 2.0 * i, "end": 2.0 * (i + 1), "text": c.text}
        | {"audio": True, "audio_source": "kokoro:af_heart", "audio_duration_s": 1.5}
        for i, c in enumerate(chapter.narration)
    ]
    timing = {
        "chapter_id": chapter.id,
        "part_id": chapter.part_id,
        "scene_class": chapter.scene_class,
        "duration": 2.0 * len(cues),
        "narrated": True,
        "audio_sources": ["kokoro:af_heart"],
        "pixel_width": 854,
        "pixel_height": 480,
        "frame_rate": 15,
        "experiments": {},
        "cues": cues,
        "quality": "draft",
    }
    chapter.video_path.parent.mkdir(parents=True, exist_ok=True)
    chapter.video_path.write_bytes(b"\x00\x00\x00\x18ftypisom")
    chapter.caption_path.parent.mkdir(parents=True, exist_ok=True)
    chapter.caption_path.write_text(build_vtt(cues), encoding="utf-8")
    chapter.timing_path.write_text(json.dumps(timing), encoding="utf-8")


def test_app_reads_packaged_media_for_learners_and_teachers(course_root):
    from streamlit.testing.v1 import AppTest

    from course_kit.ui.i18n import t

    _package_media(course_root, load_part("demo").chapter("D01"))
    at = AppTest.from_file(str(Path(__file__).resolve().parent / "fixture_course" / "app.py"), default_timeout=30)
    at.run()
    at.sidebar.radio(key="nav_page_demo").set_value("D01").run()
    assert not at.exception, at.exception
    captions = [str(c.value) for c in at.caption]
    assert t("video_caption", voice=t("narrated_synthesized")) in captions
    assert not any("has not been rendered yet" in str(i.value) for i in at.info)
    at.sidebar.radio(key="course_role").set_value("teacher").run()
    assert not at.exception, at.exception
    assert t("slides_caption") in [str(c.value) for c in at.caption]


def _downstream_script():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "check_downstream", SRC.parents[1] / "scripts" / "check_downstream.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_downstream_contract_check_accepts_consistent_media_and_flags_drift(course_root):
    from course_kit.scripts_md import write_scripts

    downstream = _downstream_script()
    _add_scenes(course_root)
    write_scripts("demo")
    d01 = load_part("demo").chapter("D01")
    _package_media(course_root, d01)
    problems, summary = downstream.contract_problems(course_root)
    assert problems == [] and (summary["scripts_compared"], summary["captions_compared"]) == (2, 1)

    d01.caption_path.write_text(d01.caption_path.read_text(encoding="utf-8").replace("first", "1st"), encoding="utf-8")
    d01.transcript_path.write_text("edited by hand", encoding="utf-8")
    problems, _ = downstream.contract_problems(course_root)
    assert problems == [
        "D01: D01_script.md differs from the generated script",
        "D01: D01.vtt differs from captions rebuilt from timing",
    ]


def test_downstream_snapshot_sees_edits_that_git_status_cannot(tmp_path):
    downstream = _downstream_script()
    repo = tmp_path / "course"
    (repo / "assets" / "video").mkdir(parents=True)
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*git, "init", "-q"], cwd=repo, check=True)
    (repo / ".gitignore").write_text("assets/video/\n", encoding="utf-8")
    (repo / "uv.lock").write_text("lock", encoding="utf-8")
    (repo / "lesson.json").write_text("{}", encoding="utf-8")
    subprocess.run([*git, "add", "-A"], cwd=repo, check=True)
    subprocess.run([*git, "commit", "-q", "-m", "init"], cwd=repo, check=True)
    (repo / "lesson.json").write_text('{"edited": 1}', encoding="utf-8")  # the author's pending change
    (repo / "notes.md").write_text("draft", encoding="utf-8")  # an untracked author file
    (repo / "assets" / "video" / "S01.mp4").write_bytes(b"video")  # ignored media

    before = downstream.snapshot(repo)
    assert downstream.snapshot_changes(before, downstream.snapshot(repo)) == []
    (repo / "lesson.json").write_text('{"edited": 2}', encoding="utf-8")  # git status still says " M"
    (repo / "notes.md").write_text("draft, overwritten", encoding="utf-8")
    (repo / "assets" / "video" / "S01.mp4").write_bytes(b"re-encoded video")
    assert downstream.snapshot_changes(before, downstream.snapshot(repo)) == [
        "file changed: lesson.json",
        "file changed: notes.md",
        "media file changed: assets/video/S01.mp4",
    ]
    (repo / "uv.lock").write_text("relocked", encoding="utf-8")
    assert downstream.snapshot_changes(before, downstream.snapshot(repo))[:2] == [
        "git status changed",
        "uv.lock changed",
    ]


HEAVY = {"manim", "av", "torch", "kokoro", "misaki", "spacy", "copier", "markitdown"}


def _loaded_after(imports: str, top_level: set[str], packages: tuple[str, ...] = ()) -> list[str]:
    """Modules from ``top_level`` (or under ``packages``) that a fresh interpreter loads for ``imports``."""
    code = (
        f"import sys; {imports}; "
        f"print([m for m in sorted(sys.modules) if m.split('.')[0] in {top_level!r} or m.startswith({packages!r})])"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    return ast.literal_eval(out.strip().splitlines()[-1])


def test_learner_app_never_loads_the_render_or_speech_stack():
    assert _loaded_after("import course_kit.ui.app", HEAVY, ("course_kit.narration", "course_kit.video")) == []


def test_command_line_and_content_modules_stay_light():
    imports = "import course_kit.cli, course_kit.registry, course_kit.scripts_md, course_kit.validate"
    imports += ", course_kit.narration.tts, course_kit.video.package"
    assert _loaded_after(imports, HEAVY | {"streamlit"}) == []


def test_exercise_services_import_only_the_standard_library():
    loaded = _loaded_after("import course_kit.exercises", HEAVY | {"streamlit", "numpy", "scipy"}, ("course_kit.ui",))
    assert loaded == []


def test_authoring_services_import_only_the_standard_library_and_light_engine_modules():
    for package in ("course_kit.authoring", "course_kit.tools", "course_kit.orchestration"):
        loaded = _loaded_after(f"import {package}", HEAVY | {"streamlit", "numpy", "scipy"}, ("course_kit.",))
        assert [m for m in loaded if not m.startswith("course_kit.")] == [], package
        heavy_engine = ("course_kit.ui", "course_kit.narration", "course_kit.factory", "course_kit.narrate_cli")
        assert not [m for m in loaded if m.startswith(heavy_engine)], package
