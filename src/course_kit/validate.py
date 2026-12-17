"""``course-kit validate``: deterministic content checks for a whole course (no Manim, no speech stack).

Checks the content contract that the app, the renderer and the narration pipeline rely on:
every part loads, chapters and activities are complete, questions have valid answers, cue ids
are sequential, narration is speakable, chapter ids are unique and every scene class exists in
``animations/<part>.py``. Optional metadata is checked when present: ``schema_version``
(course.json), ``strategy`` (lesson.json) and the chapter ``sources``, ``prerequisites`` and
``experiments`` (see :mod:`course_kit.content_schema`). The part's pedagogical strategy decides which
chapter and part fields are required (``content_schema.STRATEGY_SPECS``); strategy fields are checked
whenever they are set. Coding ``exercises`` are parsed, never run (``course-kit exercises check`` runs
them), and their ``data`` files must exist under ``data/``. When ``docs/course_outline.json`` exists
(courses made by ``course-kit new``), its schema is checked too, and so are the course-declared
tools of ``content/tools.json`` when that file exists (see :mod:`course_kit.tools`).

:func:`course_problems` returns the same problems as :class:`Problem` records (file, part, chapter
and field); :func:`validate_course` returns their messages, which the command prints.
"""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from course_kit import content_schema as schema
from course_kit.registry import ChapterSpec, CourseSpec, PartSpec, cache_clear, load_course, load_part, project_root

LANGUAGES = ("en", "fr")
PART_ID = re.compile(r"^part\d\d$")
ITEM_ID = re.compile(r"^[A-Z][A-Z0-9]*\d$")
SETTINGS_FILE, LEXICON_FILE = "content/narration_tts.json", "content/pronunciation.json"


@dataclass(frozen=True)
class Problem:
    """One validation problem: ``message`` is the line ``course-kit validate`` prints; the other fields
    say where it is (``file`` relative to the course root with ``/``; empty when not applicable)."""

    message: str
    file: str = ""
    part_id: str = ""
    chapter_id: str = ""
    field: str = ""

    def __str__(self) -> str:
        return self.message


def _schema_version(value) -> list[str]:
    where = "content/course.json: schema_version"
    if not schema.check_type(value, "int"):
        return [f"{where} must be an integer such as {schema.SCHEMA_VERSION} (found {value!r})"]
    if value > max(schema.SUPPORTED_SCHEMA_VERSIONS):
        return [
            f"{where} {value} is newer than this course-kit supports "
            f"({', '.join(map(str, schema.SUPPORTED_SCHEMA_VERSIONS))}); upgrade course-kit"
        ]
    if value not in schema.SUPPORTED_SCHEMA_VERSIONS:
        return [f"{where} {value} is not supported (supported: {schema.SUPPORTED_SCHEMA_VERSIONS})"]
    return []


def _id_list(where: str, name: str, value) -> list[str]:
    """``value`` must be a list of distinct non-empty strings."""
    if not schema.check_type(value, "list[str]") or not all(v.strip() for v in value):
        return [f"{where}: '{name}' must be a list of non-empty strings (found {value!r})"]
    duplicates = sorted({v for v in value if value.count(v) > 1})
    return [f"{where}: '{name}' lists {', '.join(duplicates)} more than once"] if duplicates else []


def _sources(where: str, ch: ChapterSpec, root: Path) -> list[str]:
    """Optional chapter ``sources``: safe paths under ``sources/`` that exist."""
    problems = _id_list(where, "sources", ch.sources)
    if not problems:
        for ref in ch.sources:
            try:
                path = schema.resolve_source(root, ref)
            except ValueError as exc:
                problems.append(f"{where}: source {ref!r} {exc}")
                continue
            if not path.exists():
                problems.append(
                    f"{where}: source {ref!r} does not exist; correct the path or add the material "
                    "(course-kit new MATERIALS COURSE_DIR converts it into sources/)"
                )
    return problems


def _prerequisites(ordered: list[tuple[str, ChapterSpec]]) -> list[Problem]:
    """Prerequisites name chapters that come earlier in the course (which also excludes cycles)."""
    position = {ch.id: i for i, (_, ch) in enumerate(ordered)}
    problems = []
    for i, (part_id, ch) in enumerate(ordered):
        where = f"content/{part_id}/lesson.json: chapter {ch.id}"
        found = _id_list(where, "prerequisites", ch.prerequisites)
        for ref in () if found else ch.prerequisites:
            if ref == ch.id:
                found.append(f"{where}: lists itself as a prerequisite")
            elif ref not in position:
                found.append(f"{where}: prerequisite {ref} is not a chapter of this course")
            elif position[ref] > i:
                found.append(f"{where}: prerequisite {ref} comes later in the course; move it or remove it")
        problems += [Problem(m, f"content/{part_id}/lesson.json", part_id, ch.id, "prerequisites") for m in found]
    return problems


def _question(where: str, q: dict, *, graded: bool) -> list[str]:
    if not isinstance(q, dict):
        return [f"{where}: must be an object (found {q!r})"]
    problems = []
    if not q.get("question") or len(q.get("options", ())) < 2:
        problems.append(f"{where}: needs a question and at least two options")
    if graded:
        if not isinstance(q.get("correct"), int) or not 0 <= q["correct"] < len(q.get("options", ())):
            problems.append(f"{where}: 'correct' must index one of the options")
        if not q.get("explanation"):
            problems.append(f"{where}: needs an explanation")
    elif not q.get("feedback"):
        problems.append(f"{where}: needs feedback")
    return problems


# --------------------------------------------------------------------------- strategy fields


def _texts(where: str, obj: object, required: tuple[str, ...], optional: tuple[str, ...] = ()) -> list[str]:
    """``obj`` is an object with non-empty strings under ``required`` and strings under ``optional``."""
    if not isinstance(obj, dict):
        return [f"{where}: must be an object (found {obj!r})"]
    problems = [f"{where}: needs a non-empty '{key}'" for key in required if not _filled(obj.get(key))]
    problems += [f"{where}: '{key}' must be text" for key in optional if key in obj and not isinstance(obj[key], str)]
    return problems


def _filled(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _text_list(where: str, value: object, name: str, minimum: int = 0) -> list[str]:
    if not schema.check_type(value, "list[str]") or not all(_filled(v) for v in value):
        return [f"{where}: '{name}' must be a list of non-empty strings"]
    if len(value) < minimum:
        return [f"{where}: '{name}' needs at least {minimum} item(s)"]
    return []


def _graded(where: str, questions: object, minimum: int) -> list[str]:
    if not schema.check_type(questions, "list[object]") or len(questions) < minimum:
        return [f"{where}: needs a list of at least {minimum} graded question(s) {schema.GRADED}"]
    problems = []
    for i, q in enumerate(questions, start=1):
        problems += _question(f"{where} question {i}", q, graded=True)
        if "hint" in q and not isinstance(q["hint"], str):
            problems.append(f"{where} question {i}: 'hint' must be text")
    return problems


def _response(where: str, value: object) -> list[str]:
    problems = _texts(where, value, ("prompt", "model_answer"))
    if not problems and "criteria" in value:
        problems += _text_list(where, value["criteria"], "criteria")
    return problems


def _worked_example(where: str, value: object) -> list[str]:
    problems = _texts(where, value, ("problem", "answer"))
    if problems:
        return problems
    steps = value.get("steps")
    if not schema.check_type(steps, "list[object]") or len(steps) < 2:
        return [f"{where}: 'steps' must list at least two steps {{title?, work, why?}}"]
    for i, step in enumerate(steps, start=1):
        problems += _texts(f"{where} step {i}", step, ("work",), ("title", "why"))
    return problems


def _problem(where: str, value: object) -> list[str]:
    problems = _texts(where, value, ("statement",))
    if not problems and "prompts" in value:
        problems += _text_list(where, value["prompts"], "prompts")
    return problems


def _milestone(where: str, value: object) -> list[str]:
    problems = _texts(where, value, ("task",), ("deliverable",))
    return problems or _text_list(where, value.get("checklist"), "checklist", 1)


def _mastery(where: str, value: object) -> list[str]:
    problems = _texts(where, value, ("remediation",))
    if problems:
        return problems
    threshold = value.get("threshold", schema.DEFAULT_MASTERY_THRESHOLD)
    if not schema.check_type(threshold, "number") or not 0 < threshold <= 1:
        problems.append(f"{where}: 'threshold' must be a number with 0 < threshold <= 1 (found {threshold!r})")
    return problems + _graded(where, value.get("questions"), 2)


def _project(where: str, value: object) -> list[str]:
    problems = _texts(where, value, ("title", "brief", "deliverable"))
    if problems:
        return problems
    rubric = value.get("rubric")
    if not schema.check_type(rubric, "list[object]") or not rubric:
        return [f"{where}: 'rubric' must list at least one criterion {{criterion, description}}"]
    for i, row in enumerate(rubric, start=1):
        problems += _texts(f"{where} rubric {i}", row, ("criterion", "description"))
    return problems


def _python(where: str, name: str, code: str) -> tuple[ast.Module | None, list[str]]:
    """Parse (never run) the Python source of an exercise field."""
    try:
        return ast.parse(code, filename=name), []
    except SyntaxError as exc:
        return None, [f"{where}: '{name}' is not valid Python (line {exc.lineno}: {exc.msg})"]


EXERCISE_KEYS = ("id", "title", "prompt", "starter", "solution", "tests", "hints", "data", "packages")


def _exercises(where: str, value: object) -> list[str]:
    if not schema.check_type(value, "list[object]") or not value:
        return [f"{where}: must be a {schema.SHAPES['exercises']}"]
    problems, seen = [], set()
    for i, ex in enumerate(value, start=1):
        at = f"{where} exercise {i}"
        found = _texts(at, ex, ("id", "title", "prompt", "starter", "solution", "tests"))
        if found:
            problems += found
            continue
        if not re.match(schema.EXERCISE_ID, ex["id"]):
            problems.append(f"{at}: 'id' must be letters, digits, '_' or '-' (at most 40; found {ex['id']!r})")
        elif ex["id"] in seen:
            problems.append(f"{at}: id {ex['id']!r} is used twice in this chapter")
        seen.add(ex["id"])
        for name in ("starter", "solution"):
            problems += _python(at, name, ex[name])[1]
        tree, found = _python(at, "tests", ex["tests"])
        problems += found
        if tree is not None and not any(
            isinstance(node, ast.FunctionDef) and node.name.startswith("test_") for node in tree.body
        ):
            problems.append(f"{at}: 'tests' must define at least one top-level function test_...()")
        for name in ("hints", "data", "packages"):
            if name in ex:
                problems += _text_list(at, ex[name], name)
        unknown = sorted(set(ex) - set(EXERCISE_KEYS))
        if unknown:
            problems.append(f"{at}: unknown key(s) {', '.join(unknown)}")
    return problems


def _exercise_data(where: str, ch: ChapterSpec, root: Path) -> list[str]:
    """Exercise ``data``: files under ``data/`` that exist, with distinct names, within the size limit."""
    problems = []
    exercises = ch.exercises if schema.check_type(ch.exercises, "list[object]") else ()
    for ex in exercises:
        refs = ex.get("data", [])
        if not schema.check_type(refs, "list[str]"):
            continue  # reported by the shape check
        names, size = set(), 0
        for ref in refs:
            try:
                path = schema.resolve_exercise_data(root, ref)
            except ValueError as exc:
                problems.append(f"{where}: exercise {ex.get('id')} data {ref!r} {exc}")
                continue
            if not path.is_file():
                problems.append(f"{where}: exercise {ex.get('id')} data {ref!r} is not a file")
                continue
            if path.name in names:
                problems.append(f"{where}: exercise {ex.get('id')} lists two data files named {path.name}")
            names.add(path.name)
            size += path.stat().st_size
        if size > schema.EXERCISE_DATA_LIMIT:
            problems.append(
                f"{where}: exercise {ex.get('id')} data files total {size} bytes "
                f"(limit {schema.EXERCISE_DATA_LIMIT}); use a smaller sample"
            )
    return problems


CHAPTER_CHECKS: dict[str, Callable[[str, object], list[str]]] = {
    "prediction": lambda where, v: _question(where, v, graded=False),
    "reflection": lambda where, v: _question(where, v, graded=True),
    "explanation": _response,
    "inquiry": lambda where, v: _texts(where, v, ("question",), ("evidence_prompt",)),
    "conclusion": _response,
    "worked_example": _worked_example,
    "practice": lambda where, v: _graded(where, v, 1),
    "problem": _problem,
    "solution": _response,
    "milestone": _milestone,
    "mastery": _mastery,
    "exercises": _exercises,
}
PART_CHECKS: dict[str, Callable[[str, object], list[str]]] = {
    "driving_problem": lambda where, v: _texts(where, v, ("scenario", "question", "model_answer")),
    "project": _project,
}


def _strategy_fields(lesson: str, ch: ChapterSpec, strategy: schema.Strategy) -> list[tuple[str, list[str]]]:
    """(field, problems) for every chapter field the strategy requires or the chapter sets."""
    found = []
    for name, check in CHAPTER_CHECKS.items():
        value = getattr(ch, name)
        # The default shell always checks its two questions, as it did before strategies existed.
        always = strategy.id == schema.DEFAULT_STRATEGY and name in ("prediction", "reflection")
        if value in ({}, ()) and not always:
            if name in strategy.chapter_fields:
                message = f"{lesson}: chapter {ch.id} needs '{name}' for strategy {strategy.id} ({schema.SHAPES[name]})"
                found.append((name, [message]))
            continue
        found.append((name, check(f"{lesson}: {ch.id} {name}", value)))
    return found


def validate_outline(path: Path) -> list[str]:
    """Schema of ``docs/course_outline.json``: parts with ordered, uniquely identified chapters."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"{path.name}: cannot be read as JSON ({exc})"]
    problems, seen = [], set()
    parts = data.get("parts")
    if not isinstance(parts, list) or not parts:
        return [f"{path.name}: 'parts' must be a non-empty list"]
    for i, part in enumerate(parts, start=1):
        pid = part.get("id", "")
        if not PART_ID.match(pid) or pid != f"part{i:02d}":
            problems.append(f"{path.name}: part {i} id must be 'part{i:02d}' (found {pid!r})")
        if not part.get("title"):
            problems.append(f"{path.name}: {pid} needs a title")
        if "strategy" in part and part["strategy"] not in schema.STRATEGIES:
            supported = ", ".join(schema.STRATEGIES)
            problems.append(f"{path.name}: {pid} strategy {part['strategy']!r} is not supported ({supported})")
        chapters = part.get("chapters")
        if not isinstance(chapters, list) or not chapters:
            problems.append(f"{path.name}: {pid} needs a non-empty 'chapters' list")
            continue
        for ch in chapters:
            cid = ch.get("id", "")
            if not ITEM_ID.match(cid) or cid in seen:
                problems.append(f"{path.name}: {pid} chapter id {cid!r} is missing, malformed or duplicated")
            seen.add(cid)
            if not ch.get("title") or not ITEM_ID.match(ch.get("activity_id", "")):
                problems.append(f"{path.name}: chapter {cid} needs a title and an activity_id")
            if not isinstance(ch.get("sources", []), list):
                problems.append(f"{path.name}: chapter {cid} 'sources' must be a list of paths")
    return problems


def course_problems(root: Path | None = None) -> list[Problem]:
    """The checks of :func:`validate_course`, each problem with the file, part, chapter and field it concerns."""
    root = root or project_root()
    cache_clear()
    return _course_checks(root, lambda: load_course(root), lambda part_id: load_part(part_id, root))


def _course_checks(
    root: Path, read_course: Callable[[], CourseSpec], read_part: Callable[[str], PartSpec]
) -> list[Problem]:
    """The checks themselves, with the loaders given (cached for the command, fresh or in memory for proposals)."""
    from course_kit.narration import tts

    problems: list[Problem] = []

    def add(messages: list[str], file: str, part_id: str = "", chapter_id: str = "", field: str = "") -> None:
        problems.extend(Problem(m, file, part_id, chapter_id, field) for m in messages)

    course_file = "content/course.json"
    try:
        course = read_course()
    except (OSError, ValueError, KeyError) as exc:
        return [Problem(f"{course_file}: {exc}", course_file)]
    if course.language not in LANGUAGES:
        add([f"{course_file}: language must be one of {LANGUAGES}"], course_file, field="language")
    add(_schema_version(course.schema_version), course_file, field="schema_version")
    if not isinstance(course.pyodide_url, str) or not course.pyodide_url.endswith("/"):
        message = f"{course_file}: pyodide_url must be the base URL of a Pyodide distribution, ending with '/'"
        add([message], course_file, field="pyodide_url")
    settings_file = SETTINGS_FILE
    try:
        settings = tts.TTSSettings.load(root)
        settings_file = LEXICON_FILE
        lexicon = tts.Lexicon.load(root)
    except (OSError, ValueError, KeyError) as exc:
        return [*problems, Problem(f"narration settings: {exc}", settings_file)]
    from course_kit import storyboard

    if (root / storyboard.STYLE).exists():
        try:
            storyboard.validate_style(storyboard.read_json(root / storyboard.STYLE))
        except (OSError, ValueError) as error:
            add([f"{storyboard.STYLE}: {error}"], storyboard.STYLE, field="visual_style")
    chapter_ids: dict[str, str] = {}
    activity_parts: dict[str, str] = {}
    ordered: list[tuple[str, ChapterSpec]] = []
    for part_id in course.parts:
        where = f"content/{part_id}"
        lesson = f"{where}/lesson.json"
        try:
            part = read_part(part_id)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            add([f"{where}: cannot be loaded ({type(exc).__name__}: {exc})"], where, part_id)
            continue
        if part.strategy not in schema.STRATEGIES:
            message = (
                f"{lesson}: strategy {part.strategy!r} is not supported (supported: "
                f"{', '.join(schema.STRATEGIES)}); remove it to use Predict → Watch → Explore → Reflect"
            )
            add([message], lesson, part_id, field="strategy")
        strategy = schema.strategy(part.strategy)
        for name, check in PART_CHECKS.items():
            value = getattr(part, name)
            if value == {}:
                if name in strategy.part_fields:
                    message = f"{lesson}: needs '{name}' for strategy {strategy.id} ({schema.SHAPES[name]})"
                    add([message], lesson, part_id, field=name)
                continue
            add(check(f"{lesson}: {name}", value), lesson, part_id, field=name)
        missing = [name for name in ("learning_outcomes", "glossary", "next_preview") if not getattr(part, name)]
        if missing:
            message = f"{lesson}: needs learning_outcomes, glossary and next_preview"
            add([message], lesson, part_id, field=",".join(missing))
        if not part.chapters:
            add([f"{lesson}: has no chapters"], lesson, part_id, field="chapters")
        used = {c.activity_id for c in part.chapters}
        if used != set(part.activities):
            message = (
                f"{lesson}: activities {sorted(part.activities)} differ from the chapters' activity ids {sorted(used)}"
            )
            add([message], lesson, part_id, field="activities")
        for aid, act in part.activities.items():
            if aid in activity_parts and activity_parts[aid] != part_id:
                message = f"{where}: activity id {aid} is also used in {activity_parts[aid]}"
                add([message], lesson, part_id, field=f"activities.{aid}")
            activity_parts[aid] = part_id
            if not act.get("title") or not act.get("try_this") or not act.get("teacher_notes"):
                message = f"{lesson}: activity {aid} needs title, try_this and teacher_notes"
                add([message], lesson, part_id, field=f"activities.{aid}")
        scene_file = f"animations/{part_id}.py"
        scenes = root / scene_file
        scene_source = scenes.read_text(encoding="utf-8") if scenes.exists() else ""
        for ch in part.chapters:
            try:
                storyboard.load_storyboard(root, ch)
            except (OSError, ValueError) as error:
                board = storyboard.board_path(ch).as_posix()
                add([f"{board}: {error}"], board, part_id, ch.id, "storyboard")
            narration = f"{where}/narration/{ch.id}.json"
            if ch.id in chapter_ids:
                message = f"{where}: chapter id {ch.id} is also used in {chapter_ids[ch.id]}"
                add([message], lesson, part_id, ch.id, "id")
            chapter_ids[ch.id] = part_id
            ordered.append((part_id, ch))
            chapter_where = f"{lesson}: chapter {ch.id}"
            add(_id_list(chapter_where, "experiments", ch.experiments), lesson, part_id, ch.id, "experiments")
            add(_sources(chapter_where, ch, root), lesson, part_id, ch.id, "sources")
            add(_exercise_data(chapter_where, ch, root), lesson, part_id, ch.id, "exercises")
            if not ch.objective or not ch.title:
                message = f"{lesson}: chapter {ch.id} needs a title and an objective"
                add([message], lesson, part_id, ch.id, "title,objective")
            for name, found in _strategy_fields(lesson, ch, strategy):
                add(found, lesson, part_id, ch.id, name)
            cues = [c.cue for c in ch.narration]
            if not cues or cues != [f"c{i:02d}" for i in range(1, len(cues) + 1)]:
                message = f"{narration}: cues must be c01, c02, ... (found {cues})"
                add([message], narration, part_id, ch.id, "segments")
            try:
                tts.chapter_segments(ch, settings, lexicon)
            except ValueError as exc:
                add([f"{narration}: {exc}"], narration, part_id, ch.id, "segments")
            if not re.search(rf"^class {re.escape(ch.scene_class)}\(", scene_source, re.M):
                message = f"{scene_file}: scene class {ch.scene_class} for {ch.id} is missing"
                add([message], scene_file, part_id, ch.id, "scene_class")
        kc = part.knowledge_check
        if kc.get("closing_prompt", "").count("___") != 2:
            message = f"{lesson}: knowledge_check.closing_prompt needs exactly two ___ blanks"
            add([message], lesson, part_id, field="knowledge_check.closing_prompt")
        if not kc.get("questions"):
            add([f"{lesson}: knowledge_check needs questions"], lesson, part_id, field="knowledge_check.questions")
        for i, q in enumerate(kc.get("questions", ()), start=1):
            found = _question(f"{lesson}: knowledge check question {i}", q, graded=True)
            add(found, lesson, part_id, field=f"knowledge_check.questions.{i}")
    problems += _prerequisites(ordered)
    outline = root / "docs" / "course_outline.json"
    if outline.exists():
        add(validate_outline(outline), "docs/course_outline.json")
    if (root / "content" / "tools.json").exists():
        from course_kit.tools.declared import declaration_problems

        problems += [Problem(d.message, d.file, field=d.field) for d in declaration_problems(Path(root))]
    return problems


def validate_course(root: Path | None = None) -> list[str]:
    return [p.message for p in course_problems(root)]


def cmd_validate(args) -> int:
    problems = validate_course()
    for p in problems:
        print(p)
    print("content OK" if not problems else f"{len(problems)} content problem(s)")
    return 1 if problems else 0


def add_parsers(sub) -> None:
    p = sub.add_parser("validate", help="check the course content (lessons, questions, narration, scenes, outline)")
    p.set_defaults(func=cmd_validate)
