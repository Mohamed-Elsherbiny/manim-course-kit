"""Course factory checks: material ingestion, scaffolding and the resumable pipeline (scripted agent)."""

from __future__ import annotations

import argparse
import base64
import json
import subprocess
import zipfile
from pathlib import Path

import pytest

from course_kit.content_schema import STRATEGIES
from course_kit.factory import ingest as ing
from course_kit.factory.agent import ScriptedAgent
from course_kit.factory.pipeline import Factory, Settings, StepFailed
from course_kit.registry import cache_clear, load_part
from course_kit.validate import validate_course, validate_outline

PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"
)


def _pptx(path: Path, image: Path) -> None:
    from pptx import Presentation
    from pptx.util import Inches

    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[1])
    slide.shapes.title.text = "The Kalman gain"
    slide.placeholders[1].text = "Blend prediction and measurement"
    slide.shapes.add_picture(str(image), Inches(1), Inches(1))
    deck.save(path)


def _notebook(path: Path) -> None:
    cells = [
        {"cell_type": "markdown", "source": ["# Mesure du rayon\n", "On estime r par moindres carrés."]},
        {
            "cell_type": "code",
            "source": ["print('r =', 0.21)"],
            "outputs": [
                {"output_type": "stream", "name": "stdout", "text": ["r = 0.21 m – estimé\n"]},
                {"output_type": "display_data", "data": {"image/png": base64.b64encode(PNG).decode()}},
                {"output_type": "error", "ename": "ValueError", "evalue": "bad radius", "traceback": []},
            ],
        },
    ]
    nb = {"cells": cells, "metadata": {"kernelspec": {"language": "python"}}, "nbformat": 4}
    path.write_text(json.dumps(nb, ensure_ascii=False), encoding="utf-8")


def test_ingest_converts_every_kind_and_is_incremental(tmp_path):
    materials, course = tmp_path / "materials", tmp_path / "course"
    (materials / "code").mkdir(parents=True)
    (materials / "brief.md").write_text("# Kalman Filtering\n\nAudience: engineers.\n", encoding="utf-8")
    (materials / "notes.tex").write_text(r"\section{Prediction} x \section{Update}", encoding="utf-8")
    (materials / "code" / "kf.py").write_text("def predict(x):\n    return x\n", encoding="utf-8")
    (materials / "figure.png").write_bytes(PNG)
    (materials / "clip.MOV").write_bytes(b"video")
    (materials / "~$lock.pptx").write_bytes(b"x")
    (materials / "data.csv").write_text("t;acc\n" + "".join(f"{k};{k * 0.5}\n" for k in range(100)), encoding="utf-8")
    _notebook(materials / "lab.ipynb")
    _pptx(materials / "slides.pptx", materials / "figure.png")
    with zipfile.ZipFile(materials / "slides.pptx", "a") as z:  # pictures the agent cannot use
        z.writestr("ppt/media/vector.emf", b"emf")
        z.writestr("ppt/media/huge.gif", b"0" * (ing.MAX_PICTURE_BYTES + 1))
    with zipfile.ZipFile(materials / "bundle.zip", "w") as z:
        z.writestr("extra/readme.md", "# Extra notes")
        z.write(materials / "figure.png", "extra/figure_copy.png")

    logged: list[str] = []
    records = {r.path: r for r in ing.ingest(materials, course, log=logged.append)}
    expected = {"brief.md", "notes.tex", "code/kf.py", "figure.png", "clip.MOV", "data.csv", "lab.ipynb"}
    expected |= {"slides.pptx", "bundle.zip", "bundle.zip/extra/readme.md", "bundle.zip/extra/figure_copy.png"}
    assert set(records) == expected
    assert records["notes.tex"].headings == ["Prediction", "Update"]
    assert "```python" in (course / records["code/kf.py"].markdown).read_text(encoding="utf-8")
    assert records["clip.MOV"].kind == "skipped" and "video" in records["clip.MOV"].note
    slides = records["slides.pptx"]
    assert slides.kind == "converted" and "The Kalman gain" in (course / slides.markdown).read_text(encoding="utf-8")
    assert slides.images and all((course / p).exists() for p in slides.images)
    assert not any(p.endswith((".emf", "huge.gif")) for p in slides.images)

    lab = records["lab.ipynb"]
    text = (course / lab.markdown).read_text(encoding="utf-8")
    assert lab.kind == "notebook" and lab.title == "Mesure du rayon"
    assert "print('r =', 0.21)" in text and "r = 0.21 m – estimé" in text and "ValueError: bad radius" in text
    assert len(lab.images) == 1 and (course / lab.images[0]).read_bytes() == PNG and lab.images[0] in text

    table = (course / records["data.csv"].markdown).read_text(encoding="utf-8")
    assert "100 rows × 2 columns" in table and "acc: 0 … 49.5, mean 24.75" in table and "sources/raw/data.csv" in table
    assert table.count("\n| ") <= ing.TABLE_PREVIEW_ROWS + 1  # a preview, not the whole table

    assert records["bundle.zip"].kind == "archive"
    assert records["bundle.zip/extra/readme.md"].kind == "text"
    assert records["bundle.zip/extra/figure_copy.png"].kind == "duplicate"
    index = json.loads((course / "sources" / "index.json").read_text(encoding="utf-8"))
    assert index["brief"] == "sources/md/brief.md.md"
    digest = (course / "sources" / "digest.md").read_text(encoding="utf-8")
    assert "Author brief" in digest and "sources/md/slides.pptx.md" in digest and "same content as" in digest

    logged.clear()
    (materials / "notes.tex").write_text(r"\section{Prediction only}", encoding="utf-8")
    again = {r.path: r for r in ing.ingest(materials, course, log=logged.append)}
    assert logged == ["  text      notes.tex"]  # only the changed file is processed again
    assert again["notes.tex"].headings == ["Prediction only"]


def test_protected_office_files_go_through_office_and_failures_are_retried(tmp_path, monkeypatch):
    materials, course = tmp_path / "materials", tmp_path / "course"
    materials.mkdir()
    (materials / "protected.pptx").write_bytes(ing.OLE_MAGIC + b"encrypted")
    calls: list[str] = []

    def office(path, images, course_root):
        calls.append(path.name)
        if len(calls) == 1:
            raise RuntimeError("Office could not open the file: no rights")
        images.mkdir(parents=True, exist_ok=True)
        (images / "slide001.png").write_bytes(PNG)
        return "<!-- Slide number: 1 -->\n# Usure\n"

    monkeypatch.setattr(ing, "_convert_office", office)
    first = ing.ingest(materials, course, log=lambda _: None)[0]
    assert first.kind == "failed" and "no rights" in first.note
    second = ing.ingest(materials, course, log=lambda _: None)[0]
    assert calls == ["protected.pptx", "protected.pptx"]
    assert second.kind == "converted" and second.title == "Usure" and "Office" in second.note
    assert second.images == ["sources/images/protected/slide001.png"]


def test_title_comes_from_the_brief_then_the_course_folder(tmp_path):
    from course_kit.factory.commands import guess_title

    materials = tmp_path / "Final Presentations"
    materials.mkdir()
    assert guess_title(materials, tmp_path / "Sensor fusion 2027") == "Sensor fusion 2027"
    assert guess_title(materials) == "Final Presentations"
    (materials / "brief.md").write_text("title: Tire Wear\n", encoding="utf-8")
    assert guess_title(materials, tmp_path / "x") == "Tire Wear"


@pytest.mark.parametrize("language", ["en", "fr"])
def test_scaffolded_course_is_valid_in_each_language(tmp_path, monkeypatch, language):
    from course_kit.factory.commands import scaffold, slugify

    assert slugify("Filtre de Kalman étendu") == "filtre-de-kalman-etendu"
    course = tmp_path / "kalman"
    scaffold(course, "Filtre de Kalman" if language == "fr" else "Kalman Filtering", language, log=lambda _: None)
    data = json.loads((course / "content" / "course.json").read_text(encoding="utf-8"))
    tts = json.loads((course / "content" / "narration_tts.json").read_text(encoding="utf-8"))
    assert data["language"] == language
    assert tts["voice"]["name"] == ("ff_siwis" if language == "fr" else "af_heart")
    assert ("spacy_model" in tts["g2p"]) == (language == "en")
    pyproject = (course / "pyproject.toml").read_text(encoding="utf-8")
    assert 'manim-course-kit = { path = "' in pyproject and '"sources"]' in pyproject  # author code is never linted
    monkeypatch.setenv("COURSE_ROOT", str(course))
    cache_clear()
    try:
        assert validate_course(course) == []
    finally:
        cache_clear()


def test_validate_reports_content_problems(course_root):
    problems = validate_course(course_root)
    assert any("scene class" in p for p in problems)  # the fixture course has no animations
    lesson_path = course_root / "content" / "demo" / "lesson.json"
    lesson = json.loads(lesson_path.read_text(encoding="utf-8"))
    lesson["knowledge_check"]["closing_prompt"] = "no blanks"
    lesson["chapters"][0]["reflection"]["correct"] = 9
    lesson_path.write_text(json.dumps(lesson), encoding="utf-8")
    problems = validate_course(course_root)
    assert any("two ___ blanks" in p for p in problems)
    assert any("D01 reflection: 'correct'" in p for p in problems)


def test_outline_schema_requires_ordered_part_ids_and_unique_chapters(tmp_path):
    path = tmp_path / "outline.json"
    good = {"parts": [{"id": "part01", "title": "A", "chapters": [{"id": "S01", "title": "x", "activity_id": "A01"}]}]}
    path.write_text(json.dumps(good), encoding="utf-8")
    assert validate_outline(path) == []
    bad = {"parts": [{"id": "part02", "title": "B", "chapters": [{"id": "S01"}, {"id": "S01"}]}]}
    path.write_text(json.dumps(bad), encoding="utf-8")
    problems = validate_outline(path)
    assert any("must be 'part01'" in p for p in problems) and any("duplicated" in p for p in problems)


# --------------------------------------------------------------------------- pipeline


OUTLINE = {
    "title": "Kalman",
    "language": "en",
    "parts": [
        {
            "id": "part01",
            "title": "Basics",
            "chapters": [
                {"id": "S01", "title": "Predict", "activity_id": "A01", "sources": ["sources/md/a.md"]},
                {"id": "S02", "title": "Update", "activity_id": "A02", "sources": []},
            ],
        },
        {"id": "part02", "title": "Extended", "chapters": [{"id": "P02S01", "title": "EKF", "activity_id": "P02A01"}]},
    ],
    "open_questions": ["Which noise model?"],
}


class FakeMedia:
    def __init__(self, fail_renders: int = 0):
        self.calls: list[tuple] = []
        self.fail_renders = fail_renders

    def missing_tools(self):
        return []

    def setup_narration(self):
        self.calls.append(("setup",))
        return True, ""

    def narrate(self, part, chapter):
        self.calls.append(("narrate", chapter))
        return True, ""

    def render(self, part, chapter, quality="draft"):
        self.calls.append(("render", chapter, quality))
        if self.fail_renders:
            self.fail_renders -= 1
            return False, "Traceback: LaTeX error in FirstLook"
        return True, ""

    def frames(self, part, chapter):
        return [f"build/frames/{chapter}_0001.0s.png"]


def _course(tmp_path: Path) -> Path:
    course = tmp_path / "course"
    (course / "content").mkdir(parents=True)
    (course / "animations").mkdir()
    (course / "content" / "course.json").write_text(
        json.dumps({"course_id": "k", "title": "Kalman", "language": "en", "parts": {"part01": "Part 1"}}),
        encoding="utf-8",
    )
    (course / ".copier-answers.yml").write_text("package_name: kalman\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=course, check=True)
    return course


def _script(review_changes_scene: bool = False):
    def script(step_id: str, prompt: str, course: Path) -> str:
        if step_id == "outline":
            (course / "docs").mkdir(exist_ok=True)
            (course / "docs" / "course_outline.json").write_text(json.dumps(OUTLINE), encoding="utf-8")
        elif step_id.startswith("chapter:"):
            _, pid, cid = step_id.split(":")
            with (course / "animations" / f"{pid}.py").open("a", encoding="utf-8") as f:
                f.write(f"# {cid}\n")
        elif step_id.startswith("review:") and review_changes_scene:
            with (course / "animations" / "part01.py").open("a", encoding="utf-8") as f:
                f.write("# layout fix\n")
        return f"did {step_id}"

    return script


def _log(course: Path) -> list[str]:
    out = subprocess.run(["git", "log", "--format=%s"], cwd=course, capture_output=True, text=True, check=True)
    return out.stdout.splitlines()


def test_preview_runs_each_step_once_commits_and_resumes(tmp_path):
    course = _course(tmp_path)
    agent, media = ScriptedAgent(_script(review_changes_scene=True)), FakeMedia()
    factory = Factory(course, agent, Settings(), gate=lambda _: [], media=media, log=lambda _: None)
    part, chapter = factory.preview()
    assert (part["id"], chapter["id"]) == ("part01", "S01")
    assert agent.calls == ["outline", "spec:part01", "chapter:part01:S01", "review:part01:S01"]
    assert ("setup",) in media.calls and media.calls.count(("render", "S01", "draft")) == 2  # re-render after review
    prompt = (course / "build" / "factory" / "prompts" / "chapter_part01_S01.md").read_text(encoding="utf-8")
    assert "template's example" in prompt and "`sources/md/a.md`" in prompt and "Course language: **English**" in prompt
    assert any("chapter:part01:S01" in s for s in _log(course))

    again = ScriptedAgent(_script())
    Factory(course, again, Settings(), gate=lambda _: [], media=FakeMedia(), log=lambda _: None).preview()
    assert again.calls == []
    report = Factory(course, again, Settings(), gate=lambda _: [], media=media, log=lambda _: None).report()
    text = report.read_text(encoding="utf-8")
    assert "| S01 | Predict | yes |" in text and "| S02 | Update | no |" in text and "Which noise model?" in text


def test_failed_checks_go_back_to_the_agent_and_a_stuck_step_can_resume(tmp_path):
    course = _course(tmp_path)
    results = iter([["pytest failed: test_x"], []])
    agent = ScriptedAgent(_script())
    factory = Factory(course, agent, Settings(media=False), gate=lambda _: next(results), log=lambda _: None)
    factory.outline_step()
    assert agent.calls == ["outline", "outline"]  # the second call is the fix round
    fix = (course / "build" / "factory" / "prompts" / "outline_fix1.md").read_text(encoding="utf-8")
    assert "pytest failed: test_x" in fix

    stuck = Factory(
        course, agent, Settings(media=False, max_fix_rounds=1), gate=lambda _: ["ruff: E501"], log=lambda _: None
    )
    with pytest.raises(StepFailed):
        stuck.spec_step(OUTLINE["parts"][0])
    assert stuck.state.steps["spec:part01"]["status"] == "failed"
    resumed = Factory(course, agent, Settings(media=False), gate=lambda _: [], log=lambda _: None)
    resumed.spec_step(OUTLINE["parts"][0])
    assert resumed.state.done("spec:part01")


def test_render_failures_are_fixed_by_the_agent(tmp_path):
    course = _course(tmp_path)
    agent = ScriptedAgent(_script())
    media = FakeMedia(fail_renders=1)
    factory = Factory(
        course,
        agent,
        Settings(review_frames=False, narration=False),
        gate=lambda _: [],
        media=media,
        log=lambda _: None,
    )
    factory.preview()
    assert "media:part01:S01" in agent.calls
    assert media.calls.count(("render", "S01", "draft")) == 2


def test_build_respects_the_limit_then_finishes_every_part(tmp_path):
    course = _course(tmp_path)
    agent = ScriptedAgent(_script())
    kwargs = {"gate": lambda _: [], "media": FakeMedia(), "log": lambda _: None}
    factory = Factory(course, agent, Settings(review_frames=False), **kwargs)
    assert factory.build(limit=1) is False
    assert factory.built_chapters() == ["S01"] and not factory.state.done("wrapup:part01")
    assert factory.build() is True
    calls = agent.calls
    assert calls.index("wrapup:part01") < calls.index("spec:part02") < calls.index("chapter:part02:P02S01")
    assert calls[-1] == "wrapup:part02" and calls.count("chapter:part01:S01") == 1
    first_p02 = (course / "build" / "factory" / "prompts" / "chapter_part02_P02S01.md").read_text(encoding="utf-8")
    assert "register `part02`" in first_p02


def test_revise_rerenders_only_chapters_whose_scene_or_narration_changed(tmp_path):
    course = _course(tmp_path)
    kwargs = {"gate": lambda _: [], "log": lambda _: None}
    Factory(course, ScriptedAgent(_script()), Settings(review_frames=False), media=FakeMedia(), **kwargs).preview()

    def revise(step_id, prompt, course):
        assert "<feedback>\nShorter intro\n</feedback>" in prompt
        (course / "docs" / "course_brief.md").write_text("shorter", encoding="utf-8")

    media = FakeMedia()
    factory = Factory(course, ScriptedAgent(revise), Settings(review_frames=False), media=media, **kwargs)
    assert factory.revise("Shorter intro") == []
    assert media.calls == []

    def revise_scene(step_id, prompt, course):
        with (course / "animations" / "part01.py").open("a", encoding="utf-8") as f:
            f.write("# shorter intro\n")

    factory = Factory(course, ScriptedAgent(revise_scene), Settings(review_frames=False), media=media, **kwargs)
    assert factory.revise("Shorter intro") == ["S01"]
    assert ("render", "S01", "draft") in media.calls and factory.state.data["revisions"] == 2


def test_revise_prompt_lists_the_recorded_sources_of_built_chapters(tmp_path):
    course = _course(tmp_path)
    kwargs = {"gate": lambda _: [], "log": lambda _: None, "media": FakeMedia()}
    Factory(course, ScriptedAgent(_script()), Settings(review_frames=False), **kwargs).preview()
    (course / "content" / "part01").mkdir()
    lesson = {
        "chapters": [
            {"id": "S01", "sources": ["sources/md/a.md", "../secret.md", "C:\\secret.md"]},
            {"id": "S02", "sources": ["sources/md/b.md"]},  # not built yet
        ]
    }
    (course / "content" / "part01" / "lesson.json").write_text(json.dumps(lesson), encoding="utf-8")
    prompts: list[str] = []
    factory = Factory(course, ScriptedAgent(lambda s, prompt, c: prompts.append(prompt)), Settings(), **kwargs)
    factory.revise("Use the cart example")
    assert "- S01: `sources/md/a.md`\n" in prompts[0]
    assert "secret" not in prompts[0] and "sources/md/b.md" not in prompts[0]


def test_copilot_agent_reports_progress_and_survives_lingering_background_processes(tmp_path):
    import sys
    import time

    from course_kit.factory.agent import CopilotAgent

    course = tmp_path / "course"
    (course / "docs").mkdir(parents=True)
    prompt = course / "prompt.md"
    prompt.write_text("task", encoding="utf-8")
    script = (
        "import subprocess, sys, time, pathlib\n"
        "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(20)'])\n"  # inherits stdout
        "time.sleep(0.6)\n"
        "pathlib.Path('docs/course_outline.md').write_text('x')\n"
        "time.sleep(0.6)\n"
        "print('outline written')\n"
    )

    class FakeCopilot(CopilotAgent):
        def command(self, prompt_file, course, log, usage):
            return [sys.executable, "-c", script]

    messages: list[str] = []
    agent = FakeCopilot(heartbeat_s=0.4, progress=messages.append)
    t0 = time.time()
    result = agent.run("outline", prompt, course)
    assert result.ok and "outline written" in result.summary
    assert time.time() - t0 < 10  # did not wait for the 20 s background process
    assert messages and any("docs/course_outline.md" in m for m in messages)


def test_command_agent_runs_any_agent_program_from_a_template(tmp_path):
    import sys

    from course_kit.factory.agent import CommandAgent, make_agent, split_command

    course = tmp_path / "my course"
    (course / "build").mkdir(parents=True)
    prompt = course / "build" / "prompt.md"
    prompt.write_text("write the outline", encoding="utf-8")
    script = tmp_path / "fake agent.py"
    script.write_text(
        "import pathlib, sys\n"
        "prompt, course, model, task = sys.argv[1:5]\n"
        "text = pathlib.Path(prompt).read_text()\n"
        "pathlib.Path(course, 'done.txt').write_text(f'{text}|{model}|{task}')\n"
        "print('agent finished')\n",
        encoding="utf-8",
    )
    template = f'"{sys.executable}" "{script}" {{prompt}} {{course}} {{model}} "{{task}}"'
    agent = make_agent("command", model="local-7b", command=template, progress=lambda m: None)

    assert isinstance(agent, CommandAgent) and agent.available() is None
    result = agent.run("outline", prompt, course)

    assert result.ok and "agent finished" in result.summary and result.premium_requests == 0.0
    assert (course / "done.txt").read_text(encoding="utf-8") == (
        "write the outline|local-7b|Read the file build/prompt.md and carry out the task it describes, "
        "completely and autonomously."
    )
    failing = make_agent("command", command=f'"{sys.executable}" -c "import sys; sys.exit(3)" {{prompt}}')
    assert not failing.run("x", prompt, course).ok

    assert split_command(r"C:\tools\agent.exe --file {prompt}") == [r"C:\tools\agent.exe", "--file", "{prompt}"]
    assert split_command('["my agent", "--msg", "{task}"]') == ["my agent", "--msg", "{task}"]
    assert "needs a command template" in CommandAgent("").available()
    assert "must pass the task" in CommandAgent(f'"{sys.executable}" --version').available()
    assert "choose a model" in CommandAgent(f'"{sys.executable}" {{prompt}} {{model}}').available()
    assert "is not on PATH" in CommandAgent("no-such-agent-program {prompt}").available()
    with pytest.raises(ValueError, match="unknown agent"):
        make_agent("teleport")


def test_agent_options_are_used_and_remembered_by_the_factory_commands(tmp_path):
    import sys

    from course_kit import cli
    from course_kit.factory import commands
    from course_kit.factory.agent import CommandAgent, CopilotAgent

    course = _course(tmp_path)
    template = f'"{sys.executable}" -c pass {{prompt}}'
    args = cli.build_parser().parse_args(
        ["build", "--course", str(course), "--no-media", "--agent", "command", "--agent-command", template,
         "--model", "local-7b"]
    )  # fmt: skip
    factory = commands._factory(args, course)
    assert isinstance(factory.agent, CommandAgent) and factory.agent.model == "local-7b"
    assert factory.agent.template == template
    again = commands._factory(cli.build_parser().parse_args(["build", "--course", str(course)]), course)
    assert isinstance(again.agent, CommandAgent) and again.agent.model == "local-7b"  # remembered
    copilot = cli.build_parser().parse_args(["build", "--course", str(course), "--agent", "copilot", "--model", "m"])
    if CopilotAgent().available() is None:
        assert isinstance(commands._factory(copilot, course).agent, CopilotAgent)


# --------------------------------------------------------------------------- strategies and timing


@pytest.mark.parametrize("strategy", [s for s in STRATEGIES if s != "pwer"])
def test_scaffolded_course_is_valid_for_every_strategy(tmp_path, monkeypatch, strategy):
    from course_kit.factory.commands import scaffold

    course = tmp_path / "course"
    scaffold(course, "Heater Models", "en", log=lambda _: None, strategy=strategy)
    lesson = json.loads((course / "content" / "part01" / "lesson.json").read_text(encoding="utf-8"))
    assert lesson["strategy"] == strategy
    assert f"strategy: {strategy}" in (course / ".copier-answers.yml").read_text(encoding="utf-8")
    monkeypatch.setenv("COURSE_ROOT", str(course))
    cache_clear()
    try:
        assert validate_course(course) == []
    finally:
        cache_clear()


def test_outline_strategy_must_be_supported(tmp_path):
    path = tmp_path / "outline.json"
    part = {
        "id": "part01",
        "title": "A",
        "strategy": "mastery",
        "chapters": [{"id": "S01", "title": "x", "activity_id": "A01"}],
    }
    path.write_text(json.dumps({"parts": [part]}), encoding="utf-8")
    assert validate_outline(path) == []
    path.write_text(json.dumps({"parts": [{**part, "strategy": "lecture"}]}), encoding="utf-8")
    assert "strategy 'lecture' is not supported" in validate_outline(path)[0]


def test_strategies_reach_the_prompts_and_every_step_reports_its_time(tmp_path):
    course = _course(tmp_path)
    outline = json.loads(json.dumps(OUTLINE))
    outline["parts"][0]["strategy"] = "mastery"

    def script(step_id: str, prompt: str, course: Path) -> str:
        if step_id == "outline":
            (course / "docs").mkdir(exist_ok=True)
            (course / "docs" / "course_outline.json").write_text(json.dumps(outline), encoding="utf-8")
        return f"did {step_id}"

    logged: list[str] = []
    factory = Factory(course, ScriptedAgent(script), Settings(media=False, strategy="auto"), gate=lambda _: [],
                      log=logged.append)  # fmt: skip
    factory.build(limit=1)
    prompts = course / "build" / "factory" / "prompts"
    outline_prompt = (prompts / "outline.md").read_text(encoding="utf-8")
    assert "Choose a pedagogical strategy for each part" in outline_prompt and "`project_based`" in outline_prompt
    chapter_prompt = (prompts / "chapter_part01_S01.md").read_text(encoding="utf-8")
    assert "strategy of this part: `mastery`" in chapter_prompt and "$strategy_guide" not in chapter_prompt
    assert "strategy of this part: `mastery`" in (prompts / "spec_part01.md").read_text(encoding="utf-8")
    assert factory.part_strategy(outline["parts"][1]) == "pwer"  # auto without a choice: the default
    assert any(line.startswith("[done] outline in ") and "elapsed" in line for line in logged)
    assert any(line.startswith("  checks passed in ") for line in logged)
    assert all(factory.state.steps[s]["wall_seconds"] >= 0 for s in ("outline", "spec:part01", "chapter:part01:S01"))
    summary = factory.timing_summary(run_seconds=75)
    assert summary.splitlines()[0] == "time by phase (all runs; this run: 1.2 min):"
    assert [line.split()[0] for line in summary.splitlines()[1:]] == ["outline", "spec", "chapter", "total"]
    report = factory.report().read_text(encoding="utf-8")
    assert (
        "## Time" in report and "| chapter | 1 |" in report and "| Step | Status | Minutes | Agent minutes |" in report
    )

    pinned = Factory(course, ScriptedAgent(script), Settings(media=False, strategy="poe"), log=lambda _: None)
    assert "Every part uses the pedagogical strategy `poe`" in pinned.strategy_instructions()
    assert (
        pinned.part_strategy({"id": "part02"}) == "poe" and pinned.part_strategy({"strategy": "mastery"}) == "mastery"
    )


def test_exercise_setting_reaches_the_chapter_prompt_and_is_kept(tmp_path):
    from course_kit.factory.commands import _settings
    from course_kit.factory.pipeline import State

    def script(step_id: str, prompt: str, course: Path) -> str:
        if step_id == "outline":
            (course / "docs").mkdir(exist_ok=True)
            (course / "docs" / "course_outline.json").write_text(json.dumps(OUTLINE), encoding="utf-8")
        return f"did {step_id}"

    prompts = {}
    for mode in ("auto", "never"):
        course = _course(tmp_path / mode)
        Factory(course, ScriptedAgent(script), Settings(media=False, exercises=mode), gate=lambda _: [],
                log=lambda _: None).build(limit=1)  # fmt: skip
        prompts[mode] = (course / "build" / "factory" / "prompts" / "chapter_part01_S01.md").read_text(encoding="utf-8")
    assert "`build-exercise`" in prompts["auto"] and "$exercise_guide" not in prompts["auto"]
    assert "leave them out of purely conceptual chapters" in prompts["auto"]
    assert "Do not add coding `exercises` to this chapter." in prompts["never"]
    assert "build-exercise" not in prompts["never"]
    course = tmp_path / "auto" / "course"
    assert _settings(argparse.Namespace(exercises="always"), State(course)).exercises == "always"
    assert _settings(argparse.Namespace(), State(course)).exercises == "always"  # kept for the next build


def test_scaffolded_example_exercise_is_sound(tmp_path, monkeypatch):
    from course_kit.exercises import check
    from course_kit.factory.commands import scaffold

    course = tmp_path / "course"
    scaffold(course, "Heater Models", "en", log=lambda _: None)
    monkeypatch.setenv("COURSE_ROOT", str(course))
    cache_clear()
    try:
        (chapter,) = load_part("part01").chapters
        results = check(course, chapter)
    finally:
        cache_clear()
    assert results and all(r.ok for r in results), [p for r in results for p in r.problems()]


def test_progress_lines_carry_the_time_and_durations_read_well(capsys):
    from course_kit.factory.pipeline import duration, say

    say("\nstopped: x\nsecond line")
    out = capsys.readouterr().out
    assert out.startswith("\n[") and "] stopped: x\nsecond line" in out
    assert [duration(s) for s in (42, 210, 3900)] == ["42 s", "3.5 min", "1 h 05 min"]


def test_scaffold_from_an_installed_release_depends_on_pypi(tmp_path, monkeypatch):
    import tomllib

    from course_kit.factory import commands

    monkeypatch.setattr(commands, "kit_checkout", lambda: None)
    monkeypatch.setattr(commands, "template_source", lambda: Path(__file__).resolve().parents[1])
    monkeypatch.setattr("course_kit.__version__", "0.3.1")
    commands.scaffold(tmp_path / "c", "Demo", "en", log=lambda _: None)
    data = tomllib.loads((tmp_path / "c" / "pyproject.toml").read_text(encoding="utf-8"))
    assert "manim-course-kit>=0.3.1" in data["project"]["dependencies"]
    assert "manim-course-kit" not in data["tool"]["uv"]["sources"]
