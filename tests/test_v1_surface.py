"""Public v1 baseline. Additions are allowed. Never regenerate to silence a removal."""

import argparse
import inspect
import json
from pathlib import Path

from course_kit import content_schema, science, storyboard
from course_kit.classroom.service import Classroom, Database
from course_kit.classroom.ui import classroom_hooks
from course_kit.cli import build_parser
from course_kit.ui.app import run
from course_kit.ui.extensions import AppHooks


def commands(parser, path="course-kit"):
    yield path
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for key, sub in sorted(action.choices.items()):
                yield from commands(sub, path + " " + key)
        elif action.dest != "help":
            for key in action.option_strings or [action.dest]:
                yield f"{path} {key} {action.nargs} {action.required} {type(action).__name__}"


def baseline():
    yield from commands(build_parser())
    for field in content_schema.FIELDS:
        default = json.dumps(field.default, sort_keys=True)
        yield f"schema1 {field.level}.{field.name} {field.kind} {field.required} {default}"
    for func in (
        run,
        AppHooks,
        classroom_hooks,
        Classroom,
        Database,
        Database.migrate,
        Database.pending,
        Classroom.submit,
        Classroom.review,
        Classroom.mine,
        Classroom.feedback,
        Classroom.add_feedback,
        Classroom.gradebook,
        Classroom.progress,
        Classroom.save_progress,
        science.gaussian,
        science.sensor_ray,
        science.covariance_ellipse,
        science.uncertainty_band,
        science.projected,
        science.experiment_fingerprint,
        science.check_experiment,
        storyboard.validate_style,
        storyboard.validate_board,
        storyboard.load_storyboard,
    ):
        name = f"{func.__module__}.{func.__qualname__}"
        for index, param in enumerate(inspect.signature(func).parameters.values()):
            position = "kw" if param.kind == param.KEYWORD_ONLY else str(index)
            yield f"{name} {position} {param.name} {param.kind.name} {param.default is param.empty}"


def test_v1_surface(course_root):
    prior = set(Path(__file__).with_name("v1-contract.txt").read_text(encoding="utf-8").splitlines())
    current = set(baseline())
    assert prior <= current, sorted(prior - current)
    assert 1 in content_schema.SUPPORTED_SCHEMA_VERSIONS
    assert not [s for s in current - prior if s.endswith(" True") and s.startswith("course_kit.")]
