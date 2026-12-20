"""Lesson-shell checks with Streamlit AppTest on the fixture course (headless; no browser)."""

from __future__ import annotations

from pathlib import Path

import pytest
from strategy_examples import use_strategy
from streamlit.testing.v1 import AppTest

from course_kit.content_schema import STRATEGIES, STRATEGY_SPECS

APP = str(Path(__file__).resolve().parent / "fixture_course" / "app.py")


def _app() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    assert not at.exception, at.exception
    return at


def _texts(at: AppTest) -> str:
    parts = []
    for kind in ("markdown", "info", "warning", "success", "error", "caption", "title", "latex", "subheader"):
        parts += [str(e.value) for e in getattr(at, kind)]
    return "\n".join(parts)


def _go(at: AppTest, page: str) -> AppTest:
    at.sidebar.radio(key="nav_page_demo").set_value(page).run()
    assert not at.exception, at.exception
    return at


@pytest.mark.usefixtures("course_root")
def test_overview_uses_course_texts_and_starts_chapter_one():
    at = _app()
    text = _texts(at)
    assert at.title[0].value == "Demo Part" and "Fixture attribution text." in text
    assert "Demo Course" in "\n".join(str(m.value) for m in at.sidebar.markdown)
    assert any(e.label.startswith("Key terms (1)") for e in at.expander)
    at.button(key="overview_start").click().run()
    assert at.title[0].value.startswith("D01")


@pytest.mark.usefixtures("course_root")
def test_chapter_shows_missing_video_transcript_and_the_course_activity():
    at = _go(_app(), "D02")
    text = _texts(at)
    assert "has not been rendered yet" in text and "course-kit render --part demo --chapter D02" in text
    assert "The time constant tau sets the speed." in text
    assert "Activity DA02 pressed 0 times" in text
    at.button(key="da02_press").click().run()
    assert "Activity DA02 pressed 1 times" in _texts(at)
    at.radio(key="refl_D02").set_value(1).run()
    at.button(key="refl_D02_btn").click().run()
    assert any(s.value.startswith("Correct.") for s in at.success)


@pytest.mark.usefixtures("course_root")
def test_knowledge_check_scores_and_teacher_mode_adds_the_guide():
    at = _go(_app(), "check")
    at.radio(key="kc_demo_q0").set_value(0)
    at.radio(key="kc_demo_q1").set_value(0)
    at.button(key="FormSubmitter:kc_demo_form-Submit answers").click().run()
    assert at.metric[0].value == "1 / 2" and "Next: nothing" in _texts(at)
    at.sidebar.radio(key="course_role").set_value("teacher").run()
    _go(at, "instructor")
    text = _texts(at)
    assert "Fixture note two." in text and "Fixture data in `data/demo/`." in text
    at.sidebar.radio(key="course_role").set_value("learner").run()
    assert "instructor" not in at.sidebar.radio(key="nav_page_demo").options


def test_every_language_has_the_same_texts_and_placeholders():
    import string

    from course_kit.ui.i18n import LANGUAGES, TEXTS

    def fields(text: str) -> set[str]:
        return {name for _, name, _, _ in string.Formatter().parse(text) if name}

    reference = TEXTS["en"]
    for lang in LANGUAGES:
        assert TEXTS[lang].keys() == reference.keys(), lang
        for key, text in TEXTS[lang].items():
            assert fields(text) == fields(reference[key]), (lang, key)


def test_french_course_shows_the_shell_in_french(course_root):
    import json

    path = course_root / "content" / "course.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**data, "language": "fr"}), encoding="utf-8")
    at = _app()
    text = _texts(at)
    assert "Vous apprendrez à" in text and "Déroulement de chaque chapitre" in text
    at = _go(at, "D02")
    assert "n'a pas encore été générée" in _texts(at)


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_slide_player_fills_every_text(course_root, lang):
    import json

    from course_kit.ui.slides import player_html

    path = course_root / "content" / "course.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**data, "language": lang}), encoding="utf-8")
    page = player_html({"url": "", "chapter": "D01", "title": "T", "slides": []})
    assert "__T_" not in page and "__LANG__" not in page and f'lang="{lang}"' in page


@pytest.mark.parametrize(
    ("base", "document", "expected"),
    [
        ("", "https://example.test/", "https://example.test/media/fixture.mp4"),
        ("", "https://example.test/~/+/", "https://example.test/~/+/media/fixture.mp4"),
        ("course", "https://example.test/course/", "https://example.test/course/media/fixture.mp4"),
    ],
)
def test_teacher_media_respects_app_mount(monkeypatch, tmp_path, base, document, expected):
    from types import SimpleNamespace
    from urllib.parse import urljoin

    from streamlit import config, runtime

    from course_kit.ui.slides import _media_url

    manager = SimpleNamespace(add=lambda *args: "/media/fixture.mp4")
    monkeypatch.setattr(runtime, "exists", lambda: True)
    monkeypatch.setattr(runtime, "get_instance", lambda: SimpleNamespace(media_file_mgr=manager))
    monkeypatch.setattr(config, "get_option", lambda name: base)
    assert urljoin(document, _media_url(tmp_path / "fixture.mp4", "test")) == expected


# --------------------------------------------------------------------------- pedagogical strategies


def _subheaders(at: AppTest) -> list[str]:
    return [str(s.value) for s in at.subheader]


@pytest.mark.parametrize("strategy", STRATEGIES)
@pytest.mark.parametrize("role", ["learner", "teacher"])
def test_every_strategy_renders_its_steps_in_order(course_root, strategy, role):
    from course_kit.ui.i18n import TEXTS

    use_strategy(course_root, strategy)
    at = _app()
    if role == "teacher":
        at.sidebar.radio(key="course_role").set_value("teacher").run()
    _go(at, "D01")
    labels = ["present" if s.renderer == "watch" and role == "teacher" else s.label
              for s in STRATEGY_SPECS[strategy].steps if not s.optional]  # fmt: skip
    titles = [s for s in _subheaders(at) if " · " in s]
    assert len(titles) == len(labels), titles
    for i, (title, name) in enumerate(zip(titles, labels, strict=True), start=1):
        assert f"{i} · {TEXTS['en'][f'step_name_{name}']}" in title
    if role == "teacher":
        _go(at, "instructor")


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_progress_summary_follows_the_strategy(course_root, monkeypatch, strategy):
    from course_kit.registry import load_part
    from course_kit.ui import app, steps

    use_strategy(course_root, strategy)
    session = {"pred_D01": 1, "refl_D01": 0, "step_D01_explanation": "It slowed down.",
               "step_D01_explanation_rating": "partly", "step_D01_practice_0": 0, "step_D01_ms_0": True,
               "step_D01_mastery_score": 1.0, "demo:D01:mastered": True, "proj_demo_rubric_0": "fully"}  # fmt: skip
    monkeypatch.setattr(app, "ss", session)
    monkeypatch.setattr(steps, "ss", session)
    text = app.progress_markdown(load_part("demo"))
    expected = {
        "pwer": "- Prediction: No\n- Reflection: Yes (correct)\n",
        "poe": "- Explain: It slowed down. (self-rating: Partly)",
        "inquiry": "- Hypothesis: No",
        "worked_examples": "- Practice: 1 / 2 correct",
        "problem_based": "Answer to the driving question: not answered",
        "project_based": "- Model: Fully",
        "mastery": "- Mastery check: 100% (mastered)",
    }[strategy]
    assert expected in text
    if strategy == "project_based":
        assert "- Milestone checklist: 1 / 2" in text and "## Project: Tank controller" in text


def test_poe_explanation_is_written_before_the_model_answer_appears(course_root):
    use_strategy(course_root, "poe")
    at = _go(_app(), "D01")
    at.radio(key="pred_D01").set_value(0).run()
    assert at.button(key="step_D01_explanation_btn").disabled
    at.text_area(key="step_D01_explanation").input("The response slowed down.").run()
    at.button(key="step_D01_explanation_btn").click().run()
    text = _texts(at)
    assert "Model answer: Explain what you observed in D01." in text and "Your prediction was: Yes" in text
    at.radio(key="step_D01_explanation_rating").set_value("partly").run()
    assert not at.exception, at.exception


def test_worked_example_reveals_steps_and_practice_has_hints(course_root):
    use_strategy(course_root, "worked_examples")
    at = _go(_app(), "D01")
    assert "x = 1" in _texts(at) and "y = 2 x" not in _texts(at)
    at.button(key="step_D01_we_shown_next").click().run()
    assert "y = 2 x" in _texts(at)
    at.button(key="step_D01_we_shown_answer").click().run()
    assert "**Answer.** y = 2" in _texts(at)
    assert any(e.label == "Hint" for e in at.expander)
    at.radio(key="step_D01_practice_0").set_value(0).run()
    at.button(key="step_D01_practice_0_btn").click().run()
    assert any(s.value.startswith("Correct.") for s in at.success)


def test_mastery_locks_later_chapters_until_the_check_is_passed(course_root):
    use_strategy(course_root, "mastery")
    at = _go(_app(), "D02")
    assert "master chapter 1 (First Chapter) first" in _texts(at)
    _go(at, "check")
    assert "unlocks when every chapter is mastered" in _texts(at)
    _go(at, "D01")
    assert at.button(key="nav_next").disabled and at.checkbox(key="demo:D01:complete").disabled
    at.radio(key="step_D01_mastery_q0").set_value(1)
    at.radio(key="step_D01_mastery_q1").set_value(0)
    at.button(key="FormSubmitter:step_D01_mastery_form-Submit").click().run()
    assert "Not yet mastered (0%; 50% needed)." in _texts(at) and "Watch D01 again." in _texts(at)
    at.button(key="step_D01_mastery_retry").click().run()
    at.radio(key="step_D01_mastery_q0").set_value(0)
    at.button(key="FormSubmitter:step_D01_mastery_form-Submit").click().run()
    assert "Mastered (50%)" in _texts(at) and not at.button(key="nav_next").disabled
    _go(at, "D02")
    assert "first" not in _texts(at).split("D02")[0] and at.title[0].value.startswith("D02")
    assert "Mastery check" in "\n".join(_subheaders(at))
    at.sidebar.radio(key="course_role").set_value("teacher").run()
    _go(at, "check")
    assert "unlocks" not in _texts(at)


def test_project_page_and_driving_problem(course_root):
    use_strategy(course_root, "project_based")
    at = _app()
    assert "Project" in at.sidebar.radio(key="nav_page_demo").options
    _go(at, "D01")
    at.checkbox(key="step_D01_ms_0").check().run()
    _go(at, "project")
    text = _texts(at)
    assert "Project: Tank controller" in at.title[0].value and "A report with plots." in text
    assert at.dataframe[0].value.iloc[0, 2] == "1/2"
    at.radio(key="proj_demo_rubric_0").set_value("partly").run()
    assert not at.exception, at.exception

    use_strategy(course_root, "problem_based")
    at = _app()
    assert "How do we keep the level steady?" in _texts(at)
    _go(at, "check")
    at.text_area(key="kc_demo_driving").input("Close the loop.").run()
    at.button(key="kc_demo_driving_btn").click().run()
    assert "Model the tank and close the loop." in _texts(at)


def test_strategy_texts_in_french(course_root):
    import json

    use_strategy(course_root, "inquiry")
    path = course_root / "content" / "course.json"
    path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), "language": "fr"}), encoding="utf-8")
    at = _go(_app(), "D01")
    titles = "\n".join(_subheaders(at))
    assert "1 · Questionner" in titles and "2 · Enquêter — DA01 : First activity" in titles
    assert "4 · Conclure" in titles
