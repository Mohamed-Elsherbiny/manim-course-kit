import pytest

from course_kit.classroom.service import Classroom, Database, Identity
from course_kit.distribution import digest
from course_kit.recovery import smoke, snapshot


def test_rehearsal(tmp_path):
    source, backup, copy = (tmp_path / name for name in ("live", "backup", "restored"))
    db = Database(source)
    db.migrate()
    student = Identity("issuer", "1")
    room = Classroom(db, "course")
    room.save_progress(student, "A", True)
    snapshot(source, backup)
    checksum = digest(backup)
    room.save_progress(student, "A", False)
    with pytest.raises(ValueError):
        snapshot(backup, copy, "incorrect")
    with pytest.raises(FileExistsError):
        snapshot(backup, source, checksum)
    snapshot(backup, copy, checksum)
    assert Classroom(Database(copy), "course").progress(student)["A"]
    assert not room.progress(student)["A"]


def test_failed_smoke():
    from unittest.mock import Mock

    page = Mock()
    page.wait_for_function.side_effect = TimeoutError
    with pytest.raises(TimeoutError):
        smoke(page, "https://demo.streamlit.app", "a" * 40, "1. Predict")
    page.get_by_text.assert_any_call("Revision " + "a" * 40, exact=True)
