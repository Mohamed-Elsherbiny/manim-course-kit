"""Educational tool registry (course_kit.tools) on copies of the fixture course.

The first tests pin what ``course-kit validate`` and ``course-kit narrate status`` print today; the
tools must reproduce it exactly.
"""

from __future__ import annotations

import json

import pytest
from test_authoring import _course, _edit, _media, _tree

from course_kit import cli, registry
from course_kit.tools import (
    EFFECTS,
    ERROR,
    INVALID_ARGUMENTS,
    OK,
    PROBLEMS,
    READ_ONLY,
    Param,
    ToolSpec,
    UnknownToolError,
    builtin,
    describe_tool,
    invoke_tool,
    list_tools,
)
from course_kit.tools.arguments import validate_arguments
from course_kit.validate import validate_course

STATUS_ALL = [
    "D01     c01:current  c02:recording",
    "D02     c01:missing  c02:missing",
    "totals: current 1, missing 2, recording 1",
    "voice af_heart · speed 0.9 · model hexgrad/Kokoro-82M@f3ff3571",
]


def _cli(root, monkeypatch, capsys, *argv) -> tuple[int, list[str]]:
    monkeypatch.setenv("COURSE_ROOT", str(root))
    registry.cache_clear()
    capsys.readouterr()
    code = cli.main(list(argv))
    return code, capsys.readouterr().out.splitlines()


def test_cli_output_of_narrate_status_is_pinned(tmp_path, monkeypatch, capsys):
    root = _course(tmp_path)
    _media(root)
    assert _cli(root, monkeypatch, capsys, "narrate", "status") == (0, STATUS_ALL)
    assert _cli(root, monkeypatch, capsys, "narrate", "status", "--part", "demo", "--chapter", "D02") == (
        0,
        ["D02     c01:missing  c02:missing", "totals: missing 2", STATUS_ALL[-1]],
    )
    _edit(root / "content" / "demo" / "narration" / "D01.json", lambda d: d["segments"][0].update(text="Edited."))
    assert _cli(root, monkeypatch, capsys, "narrate", "status")[1][0] == "D01     c01:stale  c02:recording"
    assert _cli(root, monkeypatch, capsys, "narrate", "status")[1][2] == "totals: missing 2, recording 1, stale 1"
    _edit(root / "content" / "demo" / "narration" / "D02.json", lambda d: d["segments"][0].update(text="x = $y$"))
    with pytest.raises(ValueError, match="narration text contains markup"):
        _cli(root, monkeypatch, capsys, "narrate", "status")  # the CLI's behavior, kept as is


def test_cli_output_of_validate_is_pinned(tmp_path, monkeypatch, capsys):
    root = _course(tmp_path)
    assert _cli(root, monkeypatch, capsys, "validate") == (0, ["content OK"])
    _edit(root / "content" / "demo" / "narration" / "D02.json", lambda d: d["segments"][0].update(text="x = $y$"))
    assert _cli(root, monkeypatch, capsys, "validate") == (
        1,
        [
            "content/demo/narration/D02.json: D02 c01: narration text contains markup or an equation: 'x = $y$'",
            "1 content problem(s)",
        ],
    )


# --------------------------------------------------------------------------- engine tools: parity with the CLI


def test_tools_print_and_exit_like_the_commands(tmp_path, monkeypatch, capsys):
    root = _course(tmp_path)
    _media(root)
    cases = [
        ("narration_status", {}, ("narrate", "status")),
        (
            "narration_status",
            {"part": "demo", "chapters": ["D02"]},
            ("narrate", "status", "--part", "demo", "--chapter", "D02"),
        ),
        ("validate", {}, ("validate",)),
    ]
    for name, arguments, argv in cases:
        result = invoke_tool(root, name, arguments)
        assert (result.exit_code, list(result.lines)) == _cli(root, monkeypatch, capsys, *argv), name
    status = invoke_tool(root, "narration_status")
    assert status.status == OK and status.arguments == {"part": "demo", "chapters": []}
    assert status.data["totals"] == {"current": 1, "missing": 2, "recording": 1}
    assert status.data["chapters"][0] == {
        "chapter": "D01",
        "cues": [{"cue": "c01", "status": "current"}, {"cue": "c02", "status": "recording"}],
    }
    json.loads(status.to_json())

    _edit(root / "content" / "demo" / "narration" / "D01.json", lambda d: d["segments"][0].update(text="Edited."))
    stale = invoke_tool(root, "narration_status")
    assert (stale.exit_code, list(stale.lines)) == _cli(root, monkeypatch, capsys, "narrate", "status")
    (root / "animations" / "demo.py").unlink()
    broken = invoke_tool(root, "validate")
    assert (broken.status, broken.exit_code) == (PROBLEMS, 1)
    assert (broken.exit_code, list(broken.lines)) == _cli(root, monkeypatch, capsys, "validate")
    assert {d["file"] for d in broken.data["problems"]} == {"animations/demo.py"}


def test_unspeakable_narration_is_an_error_result_with_the_lines_printed_before_the_crash(
    tmp_path, monkeypatch, capsys
):
    root = _course(tmp_path)
    _media(root)
    _edit(root / "content" / "demo" / "narration" / "D02.json", lambda d: d["segments"][0].update(text="x = $y$"))
    result = invoke_tool(root, "narration_status")
    assert (result.status, result.exit_code, result.lines) == (ERROR, 1, ("D01     c01:current  c02:recording",))
    assert "narration text contains markup" in result.diagnostics[0].message
    with pytest.raises(ValueError):
        _cli(root, monkeypatch, capsys, "narrate", "status")
    assert capsys.readouterr().out.splitlines() == list(result.lines)


# --------------------------------------------------------------------------- catalog, arguments, errors


def test_catalog_describes_every_command_and_invokes_only_read_only_tools(tmp_path):
    catalog = list_tools()
    assert [t.name for t in catalog.tools if t.invocable] == ["narration_status", "validate"]
    assert all(t.effects == READ_ONLY for t in catalog.tools if t.invocable)
    assert {"render_chapters", "narration_generate", "write_scripts", "factory_build", "environment_check"} <= set(
        catalog.names()
    )
    assert all(set(t.effects) <= set(EFFECTS) and t.cli.startswith("course-kit ") for t in catalog.tools)
    assert not any(t.name.startswith("course_") for t in catalog.tools)
    schema = describe_tool("narration_status").json_schema()
    assert schema["additionalProperties"] is False and schema["required"] == []
    assert schema["properties"]["chapters"] == {
        "type": "array",
        "items": {"type": "string"},
        "description": "chapter ids of the part; default: every chapter",
        "default": [],
        "x-choices-from": "chapters",
    }
    root = _course(tmp_path)
    before = _tree(root)
    refused = invoke_tool(root, "render_chapters", {"part": "demo"})
    assert (refused.status, refused.exit_code) == (ERROR, 1) and "approved execution plan" in refused.diagnostics[
        0
    ].message
    assert _tree(root) == before


def test_arguments_are_validated_before_anything_runs(tmp_path, monkeypatch):
    root = _course(tmp_path)

    def must_not_run(*args, **kwargs):
        raise AssertionError("the implementation ran")

    monkeypatch.setattr(builtin, "narration_status", must_not_run)
    for arguments, message in (
        ({"foo": 1}, "unknown argument 'foo' (allowed: chapters, part)"),
        ({"part": 3}, "part: must be str (found 3)"),
        ({"chapters": "D01"}, "chapters: must be list[str] (found 'D01')"),
        ({"part": "part09"}, "part: 'part09' is not a part of this course: demo"),
        ({"chapters": ["D01", "D09"]}, "chapters: 'D09' is not a chapter of demo: D01, D02"),
    ):
        result = invoke_tool(root, "narration_status", arguments)
        assert (result.status, result.exit_code) == (INVALID_ARGUMENTS, 2)
        assert [d.message for d in result.diagnostics] == [message]
    spec = ToolSpec(
        "t",
        "T",
        "s",
        (Param("n", "int", required=True), Param("q", "str", default="draft", choices=("draft", "final"))),
    )
    assert validate_arguments(spec, root, {})[1][0].message == "n: required"
    assert validate_arguments(spec, root, {"n": True})[1][0].message == "n: must be int (found True)"
    assert validate_arguments(spec, root, {"n": 1, "q": "x"})[1][0].message == "q: 'x' is not one of draft, final"
    assert validate_arguments(spec, root, {"n": 1}) == ({"n": 1, "q": "draft"}, [])


def test_misuse_raises_and_course_problems_are_results(tmp_path):
    root = _course(tmp_path)
    with pytest.raises(UnknownToolError, match="no tool 'nope'"):
        invoke_tool(root, "nope")
    with pytest.raises(TypeError):
        invoke_tool(None, "validate")
    with pytest.raises(TypeError):
        invoke_tool(root, "validate", ["not", "a", "dict"])
    missing = invoke_tool(tmp_path / "nowhere", "validate")
    assert (missing.status, missing.root) == (ERROR, None) and "not a course folder" in missing.diagnostics[0].message
    (root / "content" / "demo" / "lesson.json").write_text("{", encoding="utf-8")
    unloadable = invoke_tool(root, "narration_status")
    assert unloadable.status == ERROR and unloadable.diagnostics[0].file == "content/demo"
    assert invoke_tool(root, "validate").status == PROBLEMS


def test_two_courses_from_outside_either_with_fresh_reads_and_no_writes(tmp_path, monkeypatch):
    a, b = _course(tmp_path, "a"), _course(tmp_path, "b")
    _media(a)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    monkeypatch.setenv("COURSE_ROOT", str(tmp_path / "missing"))
    trees = {a: _tree(a), b: _tree(b)}
    totals = [invoke_tool(r, "narration_status").data["totals"] for r in (a, b, a)]
    assert totals == [
        {"current": 1, "missing": 2, "recording": 1},
        {"missing": 4},
        {"current": 1, "missing": 2, "recording": 1},
    ]
    assert [invoke_tool(r, "validate").status for r in (a, b)] == [OK, OK]
    assert invoke_tool("../b", "validate").root == b
    assert {a: _tree(a), b: _tree(b)} == trees
    (b / "animations" / "demo.py").unlink()
    assert invoke_tool(b, "validate").status == PROBLEMS and invoke_tool(a, "validate").status == OK


# --------------------------------------------------------------------------- course-declared tools


def _declare(root, tools, fmt=1, **extra) -> None:
    (root / "content" / "tools.json").write_text(json.dumps({"format": fmt, "tools": tools, **extra}), encoding="utf-8")


AUDIO = {
    "name": "course_d02_audio",
    "title": "D02 audio",
    "uses": "narration_status",
    "arguments": {"part": "demo", "chapters": ["D02"]},
}


def test_declared_tools_bind_engine_tools_with_fixed_arguments(tmp_path, monkeypatch, capsys):
    root = _course(tmp_path)
    _media(root)
    _declare(root, [AUDIO, {"name": "course_check", "uses": "validate", "summary": "Course check."}])
    catalog = list_tools(root)
    assert catalog.diagnostics == () and {"course_d02_audio", "course_check"} <= set(catalog.names())
    audio = catalog.get("course_d02_audio")
    assert (audio.source, audio.binds, audio.presets, audio.parameters, audio.title) == (
        "course",
        "narration_status",
        {"part": "demo", "chapters": ["D02"]},
        (),
        "D02 audio",
    )
    assert audio.cli == "course-kit tools run course_d02_audio" and audio.effects == READ_ONLY
    result = invoke_tool(root, "course_d02_audio")
    bound = invoke_tool(root, "narration_status", {"part": "demo", "chapters": ["D02"]})
    assert (result.tool, result.lines, result.data) == ("course_d02_audio", bound.lines, bound.data)
    overridden = invoke_tool(root, "course_d02_audio", {"part": "demo"})
    assert overridden.status == INVALID_ARGUMENTS and "fixed to 'demo'" in overridden.diagnostics[0].message
    assert invoke_tool(root, "course_check").lines == ("content OK",)
    assert _cli(root, monkeypatch, capsys, "validate") == (0, ["content OK"])
    assert list_tools().names() == [t.name for t in list_tools().tools if not t.name.startswith("course_")]


@pytest.mark.parametrize(
    "declaration,message",
    [
        ({"name": "check", "uses": "validate"}, "tools[0]: 'name' must match course_[a-z0-9_]{1,40} (found 'check')"),
        (
            {"name": "course_x"},
            "tools[0] (course_x): 'uses' must name an engine tool (narration_status, validate) (found None)",
        ),
        ({"name": "course_x", "uses": "render_chapters"}, "engine tool 'render_chapters' cannot be bound by a course"),
        ({"name": "course_x", "uses": "validate", "run": "x"}, "unknown key 'run'"),
        ({"name": "course_x", "uses": "validate", "title": ""}, "'title' must be a non-empty string"),
        (
            {"name": "course_x", "uses": "narration_status", "arguments": {"part": "p9"}},
            "tools[0] (course_x): arguments: part: 'p9' is not a part of this course: demo",
        ),
        (
            {"name": "course_x", "uses": "narration_status", "arguments": {"speed": 1}},
            "arguments: unknown argument 'speed'",
        ),
        ({"name": "course_x", "uses": "validate", "arguments": []}, "'arguments' must be an object"),
        (
            {"name": "course_x", "implementation": {"kind": "python", "entry": "pkg.mod:f"}},
            "implementation kind 'python' (course code) is not supported before Phase 4",
        ),
        ("course_x", "tools[0]: must be an object"),
    ],
)
def test_invalid_declarations_are_reported_and_left_out(tmp_path, monkeypatch, capsys, declaration, message):
    root = _course(tmp_path)
    _declare(root, [declaration, {"name": "course_ok", "uses": "validate"}])
    catalog = list_tools(root)
    assert "course_ok" in catalog.names() and "course_x" not in catalog.names()
    (problem,) = catalog.diagnostics
    assert message in problem.message and problem.file == "content/tools.json" and problem.field.startswith("tools.0")
    code, lines = _cli(root, monkeypatch, capsys, "validate")
    assert code == 1 and lines == [problem.message, "1 content problem(s)"]


def test_duplicate_names_register_none_of_them(tmp_path):
    root = _course(tmp_path)
    _declare(root, [{"name": "course_a", "uses": "validate"}, AUDIO, {"name": "course_a", "uses": "narration_status"}])
    catalog = list_tools(root)
    assert "course_a" not in catalog.names() and "course_d02_audio" in catalog.names()
    assert [d.field for d in catalog.diagnostics] == ["tools.0.name", "tools.2.name"]
    assert (
        "'course_a' is declared 2 times (tools[0], tools[2]); none of them is registered"
        in catalog.diagnostics[0].message
    )
    with pytest.raises(UnknownToolError):
        invoke_tool(root, "course_a")


@pytest.mark.parametrize(
    "content,message",
    [
        ("{", "cannot be read as JSON"),
        ("[]", "must be a JSON object"),
        ('{"tools": []}', "'format' must be 1 (found None)"),
        ('{"format": 2, "tools": []}', "'format' must be 1 (found 2)"),
        ('{"format": 1, "tools": {}}', "'tools' must be a list"),
        ('{"format": 1, "tools": [], "extra": 1}', "unknown key 'extra'"),
    ],
)
def test_malformed_tools_file_is_reported(tmp_path, content, message):
    root = _course(tmp_path)
    (root / "content" / "tools.json").write_text(content, encoding="utf-8")
    catalog = list_tools(root)
    assert any(message in d.message for d in catalog.diagnostics)
    assert not [t for t in catalog.tools if t.source == "course"]
    assert any(message in m for m in validate_course(root))


# --------------------------------------------------------------------------- command line


def test_tools_command_lists_describes_and_runs_read_only_tools(tmp_path, monkeypatch, capsys):
    root = _course(tmp_path)
    _media(root)
    _declare(root, [AUDIO])
    code, lines = _cli(root, monkeypatch, capsys, "tools", "list")
    assert code == 0 and any(line.startswith("run  validate") for line in lines)
    assert any("course_d02_audio" in line and "(course)" in line for line in lines)
    code, lines = _cli(root, monkeypatch, capsys, "tools", "list", "--json")
    assert code == 0 and "course_d02_audio" in [t["name"] for t in json.loads("\n".join(lines))["tools"]]
    code, lines = _cli(root, monkeypatch, capsys, "tools", "describe", "narration_status")
    assert code == 0 and "  effects: read; invocable: yes" in lines
    assert _cli(root, monkeypatch, capsys, "tools", "run", "validate") == _cli(root, monkeypatch, capsys, "validate")
    via_tool = _cli(root, monkeypatch, capsys, "tools", "run", "narration_status", "--arg", "chapters=D02")
    assert via_tool == _cli(root, monkeypatch, capsys, "narrate", "status", "--chapter", "D02")
    code, lines = _cli(root, monkeypatch, capsys, "tools", "run", "course_d02_audio", "--json")
    assert code == 0 and json.loads("\n".join(lines))["data"]["totals"] == {"missing": 2}
    code, lines = _cli(root, monkeypatch, capsys, "tools", "run", "render_chapters")
    assert code == 3 and lines[0].startswith("plan: render_chapters") and lines[-1].endswith(lines[-2][8:])
    code, lines = _cli(root, monkeypatch, capsys, "tools", "run", "narration_status", "--arg", "part=nope")
    assert code == 2 and lines == ["part: 'nope' is not a part of this course: demo"]
    assert _cli(root, monkeypatch, capsys, "tools", "run", "missing_tool")[0] == 2
