import pytest

from course_kit.classroom import service
from course_kit.classroom.service import Classroom, Database, Identity, identity
from course_kit.classroom.ui import reviewers


@pytest.fixture(params=["sqlite", "postgres"])
def database(request, tmp_path):
    if request.param == "sqlite":
        yield Database(tmp_path / "local.db")
    else:
        pgserver = pytest.importorskip("pgserver")
        pytest.importorskip("psycopg")
        import socket

        try:
            socket.socket(socket.AF_UNIX).close()
        except PermissionError:
            pytest.skip("Sandbox prohibits PostgreSQL sockets")
        with pgserver.get_server(tmp_path / "pg") as server:
            yield Database(server.get_uri())


def test_roles():
    assert identity({}) is None
    assert identity({"is_logged_in": True, "sub": "42"}) is None
    claims = {"is_logged_in": True, "sub": "42", "iss": "issuer"}
    teacher = identity(claims)
    config = {"first": [{"issuer": "issuer", "subject": "42"}]}
    room = Classroom(Database("unused"), "first", reviewers(config, "first"))
    assert room.role(teacher) == "instructor"
    assert room.role(None) == "anonymous"
    assert room.role(Identity("other", "42")) == "learner"
    assert not reviewers(config, "second")


def test_access(database):
    assert database.pending() == list(range(1, len(service.MIGRATIONS) + 1))
    database.migrate()
    database.migrate()
    assert database.pending() == []
    teacher = Identity("provider", "teacher")
    room = Classroom(database, "first", frozenset({teacher}))
    alice = Identity("provider", "alice")
    bob = Identity("provider", "bob")
    with database.transaction() as conn:
        for course, student in [("first", alice), ("first", bob), ("second", alice)]:
            database.execute(
                conn,
                "INSERT INTO kit_work VALUES (?,?,?,?,?,?,?,?)",
                (course, student.issuer, student.subject, "id", "item", "v1", student.subject, "now"),
            )
    assert [row[3] for row in room.mine(alice)] == ["alice"]
    assert [row[3] for row in room.mine(bob)] == ["bob"]
    assert len(room.review(teacher)) == 2
    for guest in (None, alice, bob, Identity("other", "teacher")):
        with pytest.raises(PermissionError):
            room.review(guest)
    with pytest.raises(PermissionError):
        room.mine(None)


def test_failed_upgrade_rolls_back(database, monkeypatch):
    database.migrate()
    monkeypatch.setattr(service, "MIGRATIONS", service.MIGRATIONS + ("CREATE TABLE probe (id INTEGER)", "INVALID SQL"))
    with pytest.raises(Exception, match="syntax"):
        database.migrate()
    with database.transaction() as conn:
        conn.execute("CREATE TABLE probe (id INTEGER)")
        assert conn.execute("SELECT COUNT(*) FROM kit_versions").fetchone()[0] == len(service.MIGRATIONS) - 2


def test_unconfigured_course(monkeypatch):
    from course_kit.classroom import ui
    from course_kit.ui.extensions import AppHooks

    monkeypatch.setattr(ui.st, "secrets", {})
    assert ui.classroom_hooks(None) == AppHooks()


def test_retry_and_concurrent_confirmation(database):
    from concurrent.futures import ThreadPoolExecutor

    database.migrate()
    student = Identity("issuer", "student")
    room = Classroom(database, "demo")
    args = ("same-id", "item", "v1", "after check\n")
    with ThreadPoolExecutor(4) as executor:
        assert sum(executor.map(lambda _: room.submit(student, *args), range(4))) == 1
    assert Classroom(database, "demo").mine(student)[0][3] == args[-1]
    with pytest.raises(ValueError):
        room.submit(student, *args[:-1], "changed")
    with pytest.raises(PermissionError):
        room.submit(None, *args)
    assert room.submit(student, "second", *args[1:])
    assert len(room.mine(student)) == 2


def test_snapshot_survives_failed_save(monkeypatch, tmp_path):
    from types import SimpleNamespace

    from course_kit.classroom import ui

    session = {}
    monkeypatch.setattr(ui.st, "session_state", session)
    for name in ("code", "caption", "success"):
        monkeypatch.setattr(ui.st, name, lambda *a, **kw: None)
    monkeypatch.setattr(ui.st, "button", lambda *a, **kw: True)
    event = {"action": "submit", "event": "event", "code": "current editor text\n"}
    monkeypatch.setattr(ui, "code_runner", lambda **kw: event)
    room = Classroom(Database(tmp_path / "work.db"), "demo")
    learner = Identity("issuer", "student")
    controls = ui.SubmissionControls(room, learner)
    args = (None, SimpleNamespace(part_id="part", id="S01"), {"id": "task"})
    controls.editor(*args, labels={})
    import sqlite3

    with pytest.raises(sqlite3.OperationalError):
        controls.exercise(*args)
    room.database.migrate()
    controls.exercise(*args)
    controls.editor(*args, labels={})
    controls.exercise(*args)
    assert [row[3] for row in room.mine(learner)] == [event["code"]]


def test_reflection_preview_and_reload(course_root, monkeypatch):
    import json

    import streamlit as st
    from streamlit.testing.v1 import AppTest

    monkeypatch.setattr(st, "user", st.user)
    path = course_root / "work.sqlite"
    Database(path).migrate()
    questions = {"chapters": {"D01": {"prompt": "Interpret the result", "criteria": ["Use units"]}}}
    (course_root / "content/submissions.json").write_text(json.dumps(questions), encoding="utf-8")
    script = f"""
from types import SimpleNamespace
from course_kit.classroom import ui
from course_kit.classroom.service import Database, Classroom, Identity
from course_kit.registry import load_course
course = load_course()
room = Classroom(Database({str(path)!r}),course.course_id)
student = Identity("issuer","student")
ui.st.user = SimpleNamespace(to_dict=lambda:dict(iss="issuer",sub="student",is_logged_in=True))
if not ui.account_page(room, course):
    ui.SubmissionControls(room,student).reflection(SimpleNamespace(part_id="demo"),SimpleNamespace(id="D01"))
"""
    app = AppTest.from_string(script).run()
    app.text_area[0].set_value("2 m")
    app.button[0].click().run()
    assert app.code[0].value == "2 m"
    app.text_area[0].set_value("3 m")
    app.button[1].click().run()
    assert not app.exception
    again = AppTest.from_string(script).run()
    again.sidebar.checkbox[0].check().run()
    assert [c.value for c in again.code] == ["2 m"]


def test_review_and_progress(database):
    import csv
    import io
    from datetime import UTC, datetime

    database.migrate()
    teacher = Identity("issuer", "teacher")
    alice = Identity("issuer", "alice")
    bob = Identity("issuer", "bob")
    room = Classroom(database, "a", frozenset({teacher}), {alice: "2026"}, rubrics={"q": ["pass", "revise"]})
    room.submit(alice, "work", "q", "version", "response")
    with pytest.raises(PermissionError):
        room.add_feedback(bob, alice, "work", "pass", "no")
    with pytest.raises(PermissionError):
        room.gradebook(bob)
    with pytest.raises(ValueError):
        room.add_feedback(teacher, alice, "work", "invalid", "no")
    room.add_feedback(teacher, alice, "work", "revise", "first")
    room.add_feedback(teacher, alice, "work", "pass", "=formula")
    assert len(room.feedback(alice)[alice, "work"]) == 2
    assert not room.feedback(bob)
    assert not Classroom(database, "b").feedback(alice)
    result = list(csv.reader(io.StringIO(room.gradebook(teacher))))
    assert result[1][-2:] == ["pass", "'=formula"] and result[1][2] == "2026"
    room.save_progress(alice, "c", True)
    assert Classroom(database, "a").progress(alice) == {"c": True}
    assert not room.progress(bob)
    room.save_progress(alice, "c", False)
    assert not room.progress(alice)["c"]
    late = Classroom(database, "a", deadlines={"q": datetime(2020, 1, 1, tzinfo=UTC)})
    with pytest.raises(TimeoutError):
        late.submit(alice, "late", "q", "version", "response")
    assert not late.submit(alice, "work", "q", "version", "response")


def test_review_and_progress_ui(course_root):
    from streamlit.testing.v1 import AppTest

    path = course_root / "room.sqlite"
    database = Database(path)
    database.migrate()
    student = Identity("test", "student")
    room = Classroom(database, "demo")
    room.submit(student, "id", "task", "v1", "text")
    app = AppTest.from_string(f"""
from course_kit.classroom.review import instructor_page
from course_kit.classroom.service import Classroom, Database, Identity
teacher=Identity("test","teacher")
room=Classroom(Database({str(path)!r}),"demo",frozenset({{teacher}}))
instructor_page(room,teacher)
""").run()
    assert not app.exception
    app.text_area[0].set_value("Check units")
    app.button[0].click().run()
    assert not app.exception
    assert room.feedback(student)[student, "id"][0][1] == "Check units"
    assert not app.text_area
    script = f"""
from course_kit.classroom.service import Classroom, Database, Identity
from course_kit.classroom.ui import SubmissionControls
from course_kit.ui.app import run
from course_kit.ui.extensions import AppHooks
controls=SubmissionControls(Classroom(Database({str(path)!r}),"demo"),Identity("test","student"))
run(lambda activity: None,hooks=AppHooks(progress=controls.progress))
"""
    app = AppTest.from_string(script).run()
    app.sidebar.radio(key="nav_page_demo").set_value("D01").run()
    assert not app.exception
    app.checkbox[0].check().run()
    assert any(room.progress(student).values())
    fresh = AppTest.from_string(script).run()
    fresh.sidebar.radio(key="nav_page_demo").set_value("D01").run()
    assert fresh.checkbox[0].value


def test_reference_migration(tmp_path):
    from course_kit.classroom.migration import import_course

    old = Database(tmp_path / "snapshot.db")
    new = Database(tmp_path / "target.db")
    new.migrate()
    date = "2026-01-01T10:00:00+01:00"
    with old.transaction() as conn:
        conn.execute("""CREATE TABLE submissions(student_issuer,student_subject,submission_id,part_id,chapter_id,
             item_kind,item_id,activity_version,answer_text,source_code,submitted_at,course_id)""")
        conn.execute("CREATE TABLE feedback(submission_id,comment,reviewer,reviewed_at)")
        for course in ("demo", "other"):
            conn.execute(
                "INSERT INTO submissions VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                ("issuer", "id", course, "part", "ch", "code", "code:task", "v", None, "x = 2\n", date, course),
            )
        conn.execute("INSERT INTO feedback VALUES(?,?,?,?)", ("demo", "Good", "reviewer", date))
        conn.execute(
            "INSERT INTO submissions VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            ("issuer", "id", "r", "part", "ch", "reflection", "r1", "v", "answer", None, "bad", "demo"),
        )
    room = Classroom(new, "demo")
    student = Identity("issuer", "id")
    with pytest.raises(ValueError):
        import_course(old, new, "demo", dry_run=False)
    assert not room.mine(student)
    with old.transaction() as conn:
        conn.execute("UPDATE submissions SET submitted_at=?", (date,))
    assert import_course(old, new, "demo") == (2, 1)
    assert not room.mine(student)
    assert import_course(old, new, "demo", dry_run=False) == (2, 1)
    assert {row[1]: row[3] for row in room.mine(student)} == {
        "part/ch/code/task": "x = 2\n",
        "part/ch/reflection": "answer",
    }
    assert room.feedback(student)[student, "demo"][0][1] == "Good"
    with pytest.raises(ValueError, match="empty target"):
        import_course(old, new, "demo", dry_run=False)


def test_full_submission_export(tmp_path):
    import csv
    import io

    database = Database(tmp_path / "course.db")
    database.migrate()
    student, teacher = Identity("test", "s"), Identity("test", "t")
    room = Classroom(database, "a", frozenset({teacher}))
    source = 'text = "a,b"\nprint(text)\n'
    room.submit(student, "a1", "code", "1", source)
    room.submit(student, "a2", "reflection", "2", "=SUM(1,2)")
    room.add_feedback(teacher, student, "a1", "pass", "Correct, reviewed")
    Classroom(database, "b").submit(student, "a3", "code", "1", "Private")
    with pytest.raises(PermissionError):
        room.gradebook(student, include_answers=True)
    assert "answer" not in next(csv.reader(io.StringIO(room.gradebook(teacher))))
    rows = {r["submission"]: r for r in csv.DictReader(io.StringIO(room.gradebook(teacher, include_answers=True)))}
    assert set(rows) == {"a1", "a2"}
    assert rows["a1"]["answer"] == source and rows["a1"]["feedback"] == "Correct, reviewed"
    assert rows["a2"]["answer"] == "'=SUM(1,2)"
