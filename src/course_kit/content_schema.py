"""The course content contract as data: levels, fields, defaults, schema versions and source paths.

Every field of ``content/course.json``, ``content/<part>/lesson.json`` and the narration files is
described once here. ``registry`` keeps its own loading code and ``validate`` its checks; tests
keep both, and the tables in ``docs/COMPATIBILITY_CONTRACT.md``, consistent with this description.
Standard library only.

``required`` is ``"load"`` (loading fails without it), ``"validate"`` (it loads, but
``course-kit validate`` reports it), ``"strategy"`` (required by the pedagogical strategies named in
the notes: see :data:`STRATEGY_SPECS`) or ``"no"`` (optional; ``default`` is the value used when absent).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath

# Content schema version: independent of the course-kit package version. Documents without
# ``schema_version`` are version 1 (the contract as it existed before the field was introduced).
SCHEMA_VERSION = 1
SUPPORTED_SCHEMA_VERSIONS = (1,)


# --------------------------------------------------------------------------- pedagogical strategies


@dataclass(frozen=True)
class Step:
    """One step of a chapter page: ``renderer`` draws it, ``label`` names it (app texts ``step_name_<label>``),
    ``fields`` are the chapter fields it shows; an ``optional`` step appears only when its fields are set."""

    renderer: str
    label: str
    fields: tuple[str, ...] = ()
    optional: bool = False


@dataclass(frozen=True)
class Strategy:
    """A pedagogical strategy: the ordered steps of every chapter page of a part."""

    id: str
    name: str
    steps: tuple[Step, ...]
    part_fields: tuple[str, ...] = ()
    gated: bool = False  # later chapters stay locked until the current one is mastered

    @property
    def chapter_fields(self) -> tuple[str, ...]:
        """Chapter fields every chapter of the part needs (fields of the steps that are not optional)."""
        found: list[str] = []
        for step in self.steps:
            if not step.optional:
                found += [f for f in step.fields if f not in found]
        return tuple(found)


def _steps(spec: str) -> tuple[Step, ...]:
    """``"renderer:label:field+field ..."``; a trailing ``?`` makes the step optional."""
    steps = []
    for item in spec.split():
        optional = item.endswith("?")
        renderer, label, *rest = item.rstrip("?").split(":")
        steps.append(Step(renderer, label, tuple(rest[0].split("+")) if rest and rest[0] else (), optional))
    return tuple(steps)


_REFLECT = "reflect:reflect:reflection?"
# Coding exercises run in the learner's browser; every strategy shows them after its activity step.
_CODE = "code:code:exercises?"
STRATEGY_SPECS: dict[str, Strategy] = {
    s.id: s
    for s in (
        Strategy(
            "pwer",
            "Predict → Watch → Explore → Reflect",
            _steps(f"predict:predict:prediction watch:watch explore:explore {_CODE} reflect:reflect:reflection"),
        ),
        Strategy(
            "poe",
            "Predict → Observe → Explain",
            _steps(
                f"predict:predict:prediction watch:observe explore:test {_CODE} respond:explain:explanation {_REFLECT}"
            ),
        ),
        Strategy(
            "inquiry",
            "Inquiry-based learning",
            _steps(
                f"ask:ask:inquiry+prediction explore:investigate {_CODE} watch:compare "
                f"respond:conclude:conclusion {_REFLECT}"
            ),
        ),
        Strategy(
            "worked_examples",
            "Worked examples, then independent practice",
            _steps(
                "watch:watch worked_example:study:worked_example practice:practice:practice explore:apply "
                f"{_CODE} {_REFLECT}"
            ),
        ),
        Strategy(
            "problem_based",
            "Problem-based learning",
            _steps(
                f"problem:problem:problem watch:learn explore:investigate {_CODE} respond:solve:solution {_REFLECT}"
            ),
            part_fields=("driving_problem",),
        ),
        Strategy(
            "project_based",
            "Project-based learning",
            _steps(f"watch:watch explore:explore {_CODE} milestone:milestone:milestone {_REFLECT}"),
            part_fields=("project",),
        ),
        Strategy(
            "mastery",
            "Mastery learning",
            _steps(f"predict:predict:prediction? watch:watch explore:explore {_CODE} mastery:master:mastery"),
            gated=True,
        ),
    )
}
# Pedagogical strategy of a part. "pwer" is the lesson shell: Predict -> Watch -> Explore -> Reflect.
DEFAULT_STRATEGY = "pwer"
STRATEGIES = tuple(STRATEGY_SPECS)
DEFAULT_MASTERY_THRESHOLD = 0.8

# JSON shapes of the strategy fields (also used in validation messages).
RESPONSE = "`{prompt, model_answer, criteria?}`"
GRADED = "`{question, options, correct, explanation, hint?}`"
SHAPES = {
    "prediction": "`{question, options, feedback}`",
    "reflection": "`{question, options, correct, explanation}`",
    "explanation": RESPONSE,
    "inquiry": "`{question, evidence_prompt?}`",
    "conclusion": RESPONSE,
    "worked_example": "`{problem, steps: [{title?, work, why?}] (at least 2), answer}`",
    "practice": f"list of {GRADED} (at least 1)",
    "problem": "`{statement, prompts?}`",
    "solution": RESPONSE,
    "milestone": "`{task, checklist (at least 1), deliverable?}`",
    "mastery": f"`{{threshold? (0 < t ≤ 1, default {DEFAULT_MASTERY_THRESHOLD}), questions: [{GRADED[1:-1]}] "
    "(at least 2), remediation}`",
    "driving_problem": "`{scenario, question, model_answer}`",
    "project": "`{title, brief, deliverable, rubric: [{criterion, description}] (at least 1)}`",
    "exercises": "list of `{id, title, prompt, starter, solution, tests, hints?, data?, packages?}` (at least 1)",
}
# Coding exercises: ``tests`` defines ``test_*`` functions run after the learner's code; ``data``
# names files under ``data/`` copied next to the code; ``packages`` are extra Pyodide packages.
EXERCISE_ID = r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$"
EXERCISE_DATA_DIR = "data"
EXERCISE_DATA_LIMIT = 2_000_000  # bytes of data files per exercise (sent to the browser, embedded in notebooks)
DEFAULT_PYODIDE_URL = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/"


def strategy(strategy_id: object) -> Strategy:
    """The strategy of a part (``pwer`` for unknown values, which ``validate`` reports)."""
    if isinstance(strategy_id, str) and strategy_id in STRATEGY_SPECS:
        return STRATEGY_SPECS[strategy_id]
    return STRATEGY_SPECS[DEFAULT_STRATEGY]


def needed_by(name: str) -> tuple[str, ...]:
    """Ids of the strategies that require a chapter or part field."""
    return tuple(s.id for s in STRATEGY_SPECS.values() if name in s.chapter_fields or name in s.part_fields)


def strategy_table() -> str:
    """The strategies as included in docs/COMPATIBILITY_CONTRACT.md and the README."""
    rows = ["| `strategy` | Name | Chapter steps (optional in brackets) | Required fields |", "|---|---|---|---|"]
    for s in STRATEGY_SPECS.values():
        steps = " → ".join(f"[{st.label}]" if st.optional else st.label for st in s.steps)
        required = ", ".join([*(f"`{f}`" for f in s.chapter_fields), *(f"part `{p}`" for p in s.part_fields)])
        rows.append(
            f"| `{s.id}` | {s.name} | {steps} | {required}{' · chapters gated by mastery' if s.gated else ''} |"
        )
    return "\n".join(rows)


# Chapter ``sources`` are paths relative to the course root that must stay inside this folder.
SOURCES_DIR = "sources"

LEVELS = {
    "course": "`content/course.json`",
    "part": "`content/<part>/lesson.json`",
    "chapter": "each entry of `chapters` in lesson.json",
    "activity": "each value of `activities` in lesson.json",
    "narration": "`content/<part>/narration/<chapter>.json`",
    "segment": "each entry of `segments` in a narration file (no other keys are accepted)",
    "tools": "`content/tools.json` (optional: course-declared tools; no other keys are accepted)",
    "tool": "each entry of `tools` in content/tools.json (no other keys are accepted)",
}
KINDS = ("str", "int", "number", "list[str]", "object", "list[object]", "map[str]", "map[object]")


@dataclass(frozen=True)
class Field:
    level: str
    name: str
    kind: str
    required: str = "load"
    default: object = None
    note: str = ""


def _f(level: str, spec: str, **kw) -> tuple[Field, ...]:
    """Fields of one level from ``"name:kind name:kind ..."`` sharing the keyword arguments."""
    return tuple(Field(level, *item.split(":"), **kw) for item in spec.split())


FIELDS: tuple[Field, ...] = (
    *_f("course", "course_id:str title:str"),
    Field("course", "parts", "map[str]", note="ordered: part id -> sidebar label; not empty"),
    Field("course", "page_title", "str", "no", None, "default: the value of `title`"),
    Field("course", "page_icon", "str", "no", ":material/school:"),
    Field("course", "language", "str", "no", "en", "`en` or `fr`"),
    *_f("course", "attribution:str data_note:str", required="no", default=""),
    Field("course", "runtime_modules", "list[str]", "no", []),
    Field("course", "narration_preview", "object", "no", {}, '`{part, cues: ["CHAPTER/cue"]}`'),
    Field("course", "schema_version", "int", "no", SCHEMA_VERSION, "supported: 1"),
    Field(
        "course",
        "pyodide_url",
        "str",
        "no",
        DEFAULT_PYODIDE_URL,
        "base URL of the Pyodide distribution that runs coding exercises in the browser (a local copy works offline)",
    ),
    *_f("part", "part_id:str title:str short_title:str teaching_sequence:list[str]"),
    Field("part", "chapters", "list[object]"),
    Field("part", "activities", "map[object]", note="activity id -> activity; ids equal the chapters' activity ids"),
    Field("part", "media_edition", "str", "no", ""),
    *_f("part", "learning_outcomes:list[str]", required="validate", default=[]),
    Field("part", "glossary", "map[str]", "validate", {}),
    Field("part", "next_preview", "str", "validate", ""),
    Field("part", "knowledge_check", "object", "validate", {}, "`{questions, closing_prompt}` with two `___`"),
    Field("part", "strategy", "str", "no", DEFAULT_STRATEGY, "supported: " + ", ".join(f"`{s}`" for s in STRATEGIES)),
    Field(
        "part", "driving_problem", "object", "strategy", {}, f"{SHAPES['driving_problem']}; required by `problem_based`"
    ),
    Field("part", "project", "object", "strategy", {}, f"{SHAPES['project']}; required by `project_based`"),
    *_f("chapter", "id:str title:str scene_class:str objective:str activity_id:str"),
    Field("chapter", "target_duration_s", "number"),
    Field(
        "chapter",
        "prediction",
        "object",
        "strategy",
        note=f"{SHAPES['prediction']}; required by `pwer` (loading fails without it), `poe`, `inquiry`",
    ),
    Field(
        "chapter",
        "reflection",
        "object",
        "strategy",
        note=f"{SHAPES['reflection']}; required by `pwer` (loading fails without it); optional step elsewhere",
    ),
    Field("chapter", "sources", "list[str]", "no", [], "paths under `sources/`, relative to the course root"),
    Field("chapter", "prerequisites", "list[str]", "no", [], "ids of earlier chapters of the course"),
    Field("chapter", "experiments", "list[str]", "no", [], "opaque, course-defined experiment keys"),
    *(
        Field(
            "chapter",
            name,
            "list[object]" if name == "practice" else "object",
            "strategy",
            [] if name == "practice" else {},
            f"{SHAPES[name]}; required by `{by}`",
        )
        for name, by in (
            ("explanation", "poe"),
            ("inquiry", "inquiry"),
            ("conclusion", "inquiry"),
            ("worked_example", "worked_examples"),
            ("practice", "worked_examples"),
            ("problem", "problem_based"),
            ("solution", "problem_based"),
            ("milestone", "project_based"),
            ("mastery", "mastery"),
        )
    ),
    Field(
        "chapter",
        "exercises",
        "list[object]",
        "strategy",
        [],
        f"{SHAPES['exercises']}; required by no strategy: the optional `code` step of every strategy shows them",
    ),
    *_f("activity", "title:str try_this:list[str] teacher_notes:str", required="validate"),
    Field("narration", "chapter_id", "str", note="equals the file's chapter id"),
    Field("narration", "segments", "list[object]", note="cues `c01`, `c02`, ... in order"),
    *_f("narration", "equations:list[str] labels:list[str]", required="no", default=[]),
    *_f("segment", "cue:str beat:str"),
    Field("segment", "text", "str", note="plain speakable prose, no markup or equations"),
    Field("tools", "format", "int", "validate", note="1"),
    Field("tools", "tools", "list[object]", "validate", note="tool declarations"),
    Field("tool", "name", "str", "validate", note="`course_[a-z0-9_]{1,40}`; unique in the file"),
    Field("tool", "uses", "str", "validate", note="a declarable engine tool (`validate`, `narration_status`)"),
    Field("tool", "title", "str", "no", None, "default: the engine tool's title"),
    Field("tool", "summary", "str", "no", None, "default: the engine tool's summary"),
    Field("tool", "arguments", "object", "no", {}, "fixed arguments of the engine tool; callers cannot override them"),
    Field("tool", "implementation", "object", "no", None, "reserved: course code (`kind: python`) from Phase 4"),
)


def fields(level: str) -> tuple[Field, ...]:
    return tuple(f for f in FIELDS if f.level == level)


def check_type(value: object, kind: str) -> bool:
    """Whether a JSON value has the given kind (tuples count as lists)."""
    if kind == "str":
        return isinstance(value, str)
    if kind == "int":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "number":
        return isinstance(value, int | float) and not isinstance(value, bool)
    if kind == "object":
        return isinstance(value, dict)
    if kind.startswith("list["):
        item = kind[5:-1]
        return isinstance(value, list | tuple) and all(check_type(v, item) for v in value)
    if kind.startswith("map["):
        item = kind[4:-1]
        return isinstance(value, dict) and all(isinstance(k, str) and check_type(v, item) for k, v in value.items())
    raise ValueError(f"unknown kind {kind!r}")


def markdown_table(level: str) -> str:
    """The field table of one level, as included in docs/COMPATIBILITY_CONTRACT.md."""
    rows = ["| Field | Type | Required | Default when absent | Notes |", "|---|---|---|---|---|"]
    for f in fields(level):
        if f.default is None:
            default = "see notes" if f.required == "no" else "—"
        else:
            default = f"`{_json(f.default)}`"
        rows.append(f"| `{f.name}` | {f.kind} | {f.required} | {default} | {f.note} |")
    return "\n".join(rows)


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)


def resolve_source(root: Path, ref: str) -> Path:
    """The file or folder a chapter ``sources`` entry names, never outside ``<root>/sources``.

    ``ref`` is relative to the course root and starts with ``sources/`` (either slash). Absolute
    paths, drive letters, UNC paths, ``..`` segments, colons (Windows alternate data streams) and
    links or junctions that lead outside ``sources/`` raise ``ValueError``. The path is not read;
    it may not exist.
    """
    return _resolve_inside(root, ref, SOURCES_DIR, "sources/md/notes.md.md")


def resolve_exercise_data(root: Path, ref: str) -> Path:
    """The file an exercise ``data`` entry names, never outside ``<root>/data`` (same rules as sources)."""
    return _resolve_inside(root, ref, EXERCISE_DATA_DIR, "data/part01/step.csv")


def _resolve_inside(root: Path, ref: str, folder: str, example: str) -> Path:
    if not isinstance(ref, str) or not ref.strip():
        raise ValueError("must be a non-empty path")
    win = PureWindowsPath(ref)
    if win.drive or win.root:
        raise ValueError("must be relative to the course folder, not absolute")
    parts = win.parts
    if ".." in parts:
        raise ValueError("must not contain '..'")
    if any(":" in p for p in parts):
        raise ValueError("must not contain ':'")
    if len(parts) < 2 or parts[0] != folder:
        raise ValueError(f"must name a file or folder inside {folder}/ (for example {example})")
    base = (Path(root) / folder).resolve()
    path = base.joinpath(*parts[1:]).resolve()
    if not path.is_relative_to(base):
        raise ValueError(f"leads outside {folder}/ through a link or junction")
    return path
