"""Readable narration scripts: ``content/<part>/narration/<chapter>_script.md``.

Generated from ``lesson.json`` and the chapter narration JSON, so reviewers and voice talent read
exactly what the captions and the speech engine use.
"""

from __future__ import annotations

from pathlib import Path

from course_kit._atomic import write_text_atomic
from course_kit.content_schema import DEFAULT_MASTERY_THRESHOLD
from course_kit.registry import ChapterSpec, load_part


def _answers(options, correct) -> list[str]:
    return [
        f"{'**' if i == correct else ''}{chr(65 + i)}. {o}{'**' if i == correct else ''}" for i, o in enumerate(options)
    ]


def _response(title: str, r: dict) -> list[str]:
    lines = [f"## {title}", "", r["prompt"], "", f"*Model answer:* {r['model_answer']}", ""]
    if r.get("criteria"):
        lines += ["*Self-check criteria:*", ""] + [f"- {c}" for c in r["criteria"]] + [""]
    return lines


def _graded(title: str, questions) -> list[str]:
    lines = [f"## {title}", ""]
    for i, q in enumerate(questions, start=1):
        lines += [f"{i}. {q['question']}", ""] + _answers(q["options"], q["correct"])
        lines += ["", f"*Explanation:* {q['explanation']}"] + ([f"*Hint:* {q['hint']}"] if q.get("hint") else [])
        lines.append("")
    return lines


def _before_narration(ch: ChapterSpec) -> list[str]:
    lines = []
    if ch.inquiry:
        lines += ["## Inquiry question", "", ch.inquiry["question"], ""]
        if ch.inquiry.get("evidence_prompt"):
            lines += [f"*Evidence to collect:* {ch.inquiry['evidence_prompt']}", ""]
    if ch.problem:
        lines += ["## Problem", "", ch.problem["statement"], ""] + [f"- {p}" for p in ch.problem.get("prompts", [])]
        lines += [""] if ch.problem.get("prompts") else []
    if ch.prediction:
        lines += ["## Prediction question", "", ch.prediction["question"], ""]
    return lines


def _after_narration(ch: ChapterSpec) -> list[str]:
    lines = []
    if ch.reflection:
        r = ch.reflection
        lines += ["## Reflection question", "", r["question"], ""] + _answers(r["options"], r["correct"])
        lines += ["", f"*Explanation:* {r['explanation']}", ""]
    if ch.explanation:
        lines += _response("Explanation (Predict–Observe–Explain)", ch.explanation)
    if ch.conclusion:
        lines += _response("Conclusion", ch.conclusion)
    if ch.solution:
        lines += _response("Solution", ch.solution)
    if ch.worked_example:
        we = ch.worked_example
        lines += ["## Worked example", "", we["problem"], ""]
        for i, step in enumerate(we["steps"], start=1):
            lines.append(f"{i}. {step.get('title', '') + ': ' if step.get('title') else ''}{step['work']}")
            if step.get("why"):
                lines.append(f"   *Why:* {step['why']}")
        lines += ["", f"*Answer:* {we['answer']}", ""]
    if ch.practice:
        lines += _graded("Independent practice", ch.practice)
    if ch.milestone:
        m = ch.milestone
        lines += ["## Project milestone", "", m["task"], ""] + [f"- [ ] {item}" for item in m["checklist"]] + [""]
        if m.get("deliverable"):
            lines += [f"*Deliverable:* {m['deliverable']}", ""]
    if ch.mastery:
        threshold = ch.mastery.get("threshold", DEFAULT_MASTERY_THRESHOLD)
        lines += _graded(f"Mastery check (pass mark {threshold:.0%})", ch.mastery["questions"])
        lines += [f"*Remediation:* {ch.mastery['remediation']}", ""]
    if ch.exercises:
        lines += _exercises(ch.exercises)
    return lines


def _code(title: str, code: str) -> list[str]:
    return [f"*{title}:*", "", "```python", code.rstrip("\n"), "```", ""]


def _exercises(exercises) -> list[str]:
    lines = ["## Coding exercises", ""]
    for i, ex in enumerate(exercises, start=1):
        lines += [f"### {i}. {ex['title']} (`{ex['id']}`)", "", ex["prompt"], ""]
        if ex.get("data"):
            lines += [f"*Data:* {', '.join(f'`{d}`' for d in ex['data'])}", ""]
        if ex.get("packages"):
            lines += [f"*Extra packages:* {', '.join(ex['packages'])}", ""]
        lines += [f"*Hint:* {h}" for h in ex.get("hints", [])] + ([""] if ex.get("hints") else [])
        lines += _code("Starter code", ex["starter"]) + _code("Solution", ex["solution"])
        lines += _code("Tests", ex["tests"])
    return lines


def chapter_script(ch: ChapterSpec) -> str:
    lines = [
        f"# {ch.id} — {ch.title}",
        "",
        f"*Scene class:* `{ch.scene_class}` · *target duration:* about {ch.target_duration_s:.0f} s · "
        f"*words:* {ch.word_count} · *activity:* {ch.activity_id}",
        "",
        "## Learning objective",
        "",
        ch.objective,
        "",
        *_before_narration(ch),
        "## Narration (caption cues and animation beats)",
        "",
    ]
    for c in ch.narration:
        lines += [f"**{c.cue} · beat `{c.beat}`**", "", c.text, ""]
    if ch.equations:
        lines += ["## Equations", ""] + [f"- `{e}`" for e in ch.equations] + [""]
    if ch.labels:
        lines += ["## On-screen labels", ""] + [f"- {lab}" for lab in ch.labels] + [""]
    lines += _after_narration(ch)
    lines += [
        "## Recording notes",
        "",
        f"Record each cue as `assets/audio/{ch.part_id}/{ch.id}_<cue>.wav` (for example "
        f"`{ch.id}_{ch.narration[0].cue}.wav`). The scene then waits for the measured "
        "recording length instead of the reading-time estimate.",
        "",
    ]
    return "\n".join(lines)


def write_scripts(part_id: str) -> list[Path]:
    paths = []
    for ch in load_part(part_id).chapters:
        write_text_atomic(ch.transcript_path, chapter_script(ch), newline="\n")
        paths.append(ch.transcript_path)
    return paths
