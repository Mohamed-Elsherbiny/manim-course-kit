"""Valid example fields for every pedagogical strategy, applied to a copy of the fixture course."""

from __future__ import annotations

import json
from pathlib import Path

from course_kit.registry import cache_clear


def response(prompt: str) -> dict:
    return {"prompt": prompt, "model_answer": f"Model answer: {prompt}", "criteria": ["Names the cause.", "Uses data."]}


def graded(question: str, correct: int = 0, hint: str = "") -> dict:
    q = {"question": question, "options": ["Right", "Wrong"], "correct": correct, "explanation": f"Because {question}"}
    return {**q, "hint": hint} if hint else q


CHAPTER = {
    "poe": lambda cid: {"explanation": response(f"Explain what you observed in {cid}.")},
    "inquiry": lambda cid: {
        "inquiry": {"question": f"What drives {cid}?", "evidence_prompt": "Record what you see."},
        "conclusion": response(f"What do you conclude about {cid}?"),
    },
    "worked_examples": lambda cid: {
        "worked_example": {
            "problem": f"Solve the example of {cid}.",
            "steps": [{"title": "Set up", "work": "x = 1", "why": "Start."}, {"work": "y = 2 x", "why": "Double."}],
            "answer": "y = 2",
        },
        "practice": [graded(f"First practice of {cid}?", hint="Look at step 2."), graded("Second?", 1)],
    },
    "problem_based": lambda cid: {
        "problem": {"statement": f"The plant of {cid} drifts.", "prompts": ["What do we know?"]},
        "solution": response(f"Propose a fix for {cid}."),
    },
    "project_based": lambda cid: {
        "milestone": {
            "task": f"Build the model of {cid}.",
            "checklist": ["Collect data", "Fit"],
            "deliverable": "A plot",
        }
    },
    "mastery": lambda cid: {
        "mastery": {
            "threshold": 0.5,
            "questions": [graded(f"Mastery one of {cid}?"), graded(f"Mastery two of {cid}?", 1)],
            "remediation": f"Watch {cid} again.",
        }
    },
}
PART = {
    "problem_based": {
        "driving_problem": {
            "scenario": "A tank overflows.",
            "question": "How do we keep the level steady?",
            "model_answer": "Model the tank and close the loop.",
        }
    },
    "project_based": {
        "project": {
            "title": "Tank controller",
            "brief": "Design a controller for the tank.",
            "deliverable": "A report with plots.",
            "rubric": [{"criterion": "Model", "description": "The model fits the data."}],
        }
    },
}


CHAPTER_FIELDS = ("explanation", "inquiry", "conclusion", "worked_example", "practice", "problem", "solution",
                  "milestone", "mastery")  # fmt: skip
PART_FIELDS = ("driving_problem", "project")

EXERCISE = {
    "id": "mean",
    "title": "Average the samples",
    "prompt": "Write `mean(values)`, the average of a list of numbers, and use it on `samples.txt`.",
    "starter": "def mean(values):\n    return 0.0\n",
    "solution": "def mean(values):\n    return sum(values) / len(values)\n\n\nprint(mean([1, 2, 3]))\n",
    "tests": (
        "def test_simple():\n"
        "    assert mean([1, 2, 3]) == 2, 'mean([1, 2, 3]) should be 2'\n\n\n"
        "def test_file():\n"
        "    values = [float(v) for v in open('samples.txt').read().split()]\n"
        "    assert abs(mean(values) - 2.5) < 1e-9, 'the mean of samples.txt is 2.5'\n"
    ),
    "hints": ["Divide the sum by the number of values."],
    "data": ["data/demo/samples.txt"],
}


def add_exercises(root: Path, chapter: int = 0, exercises: list[dict] | None = None) -> dict:
    """Give a fixture chapter coding exercises (with their data file); returns the lesson data."""
    data = root / "data" / "demo"
    data.mkdir(parents=True, exist_ok=True)
    (data / "samples.txt").write_text("1 2 3 4\n", encoding="utf-8")
    path = root / "content" / "demo" / "lesson.json"
    lesson = json.loads(path.read_text(encoding="utf-8"))
    lesson["chapters"][chapter]["exercises"] = [dict(EXERCISE)] if exercises is None else exercises
    path.write_text(json.dumps(lesson, indent=2, ensure_ascii=False), encoding="utf-8")
    cache_clear()
    return lesson


def use_strategy(root: Path, strategy: str, *, keep_questions: bool = False) -> dict:
    """Switch the fixture's demo part to ``strategy`` with valid fields; returns the lesson data.

    Without ``keep_questions`` the prediction and reflection are removed where the strategy does not
    require them, so the optional steps stay hidden.
    """
    from course_kit.content_schema import STRATEGY_SPECS

    path = root / "content" / "demo" / "lesson.json"
    lesson = json.loads(path.read_text(encoding="utf-8"))
    spec = STRATEGY_SPECS[strategy]
    lesson["strategy"] = strategy
    for name in PART_FIELDS:
        lesson.pop(name, None)
    lesson.update(PART.get(strategy, {}))
    for ch in lesson["chapters"]:
        for name in CHAPTER_FIELDS:
            ch.pop(name, None)
        ch.update(CHAPTER.get(strategy, lambda _: {})(ch["id"]))
        if not keep_questions:
            for name in ("prediction", "reflection"):
                if name not in spec.chapter_fields:
                    ch.pop(name, None)
    path.write_text(json.dumps(lesson, indent=2, ensure_ascii=False), encoding="utf-8")
    cache_clear()
    return lesson
