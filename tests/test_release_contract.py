import inspect
import json
from dataclasses import fields

import pytest

from course_kit.cli import build_parser
from course_kit.migrate import explicit, migrate
from course_kit.ui.app import run
from course_kit.ui.extensions import AppHooks


def test_upgrade(course_root, tmp_path):
    p = course_root / "content/course.json"
    old = p.read_bytes()
    backup = tmp_path / "old"
    token = migrate(course_root)
    assert p.read_bytes() == old
    with pytest.raises(ValueError):
        migrate(course_root, backup, approve="wrong")
    assert not backup.exists()
    migrate(course_root, backup, approve=token)
    new = p.read_bytes()
    assert json.loads(new) == {**json.loads(old), "schema_version": 1}
    assert migrate(course_root) is None
    undo = migrate(course_root, backup, True)
    p.write_bytes(new + b" ")
    with pytest.raises(ValueError):
        migrate(course_root, backup, True, undo)
    p.write_bytes(new)
    migrate(course_root, backup, True, undo)
    assert p.read_bytes() == old
    with pytest.raises(ValueError):
        explicit(b'{"course_id":"x","parts":{"a":"b"},"schema_version":2}')


def test_extension_surface(course_root):
    assert {"progress", "account_page", "editor", "after_exercise", "after_chapter"} <= {
        f.name for f in fields(AppHooks)
    }
    inspect.signature(run).bind(lambda _: None)
    inspect.signature(run).bind(lambda _: None, hooks=AppHooks())
    parser = build_parser()
    for argv in [
        "deploy guide",
        "deploy publish --catalog",
        "migrate",
        "recovery snapshot a b",
        "handouts --part demo --chapter D01 --out notes",
        "editions fr --review review.json",
        "bundle --part demo --chapter D01 --out demo.zip",
        "quality --part demo --chapter D01",
    ]:
        assert callable(parser.parse_args(argv.split()).func)
