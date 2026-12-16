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
    database.migrate()
    database.migrate()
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
        assert conn.execute("SELECT COUNT(*) FROM kit_versions").fetchone()[0] == 1


def test_unconfigured_course(monkeypatch):
    from course_kit.classroom import ui
    from course_kit.ui.extensions import AppHooks

    monkeypatch.setattr(ui.st, "secrets", {})
    assert ui.classroom_hooks(None) == AppHooks()
