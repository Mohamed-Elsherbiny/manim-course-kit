"""Course-scoped authorization and transactional storage for learner work."""

import sqlite3
from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

MIGRATIONS = (
    """CREATE TABLE kit_work (
        course TEXT NOT NULL, issuer TEXT NOT NULL, subject TEXT NOT NULL,
        work_id TEXT NOT NULL, item TEXT NOT NULL, version TEXT NOT NULL,
        answer TEXT NOT NULL, created TEXT NOT NULL,
        PRIMARY KEY (course, issuer, subject, work_id)
    )""",
)


@dataclass(frozen=True)
class Identity:
    issuer: str
    subject: str

    def __post_init__(self):
        if not all(isinstance(s, str) and s.strip() for s in (self.issuer, self.subject)):
            raise ValueError("Both issuer and subject are required.")


def identity(user: Mapping) -> Identity | None:
    """Read trusted Streamlit OIDC claims. Anonymous and incomplete sessions have no identity."""
    if user.get("is_logged_in") is not True:
        return None
    try:
        return Identity(user.get("iss"), user.get("sub"))
    except ValueError:
        return None


@dataclass(frozen=True)
class Database:
    """Use a file path for local SQLite or a PostgreSQL connection URI."""

    location: str | Path = field(repr=False)

    @property
    def postgres(self):
        return str(self.location).startswith(("postgresql://", "postgres://"))

    @contextmanager
    def transaction(self, *, migration=False):
        if self.postgres:
            import psycopg

            conn = psycopg.connect(str(self.location), prepare_threshold=None, connect_timeout=10)
        else:
            conn = sqlite3.connect(self.location, timeout=10)
        try:
            if migration:
                if self.postgres:
                    conn.execute("SELECT pg_advisory_xact_lock(61741003)")
                else:
                    conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    def migrate(self):
        """Apply pending migrations atomically under a database lock."""
        with self.transaction(migration=True) as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS kit_versions (version INTEGER PRIMARY KEY)")
            if self.postgres:
                conn.execute("ALTER TABLE kit_versions ENABLE ROW LEVEL SECURITY")
            versions = [row[0] for row in conn.execute("SELECT version FROM kit_versions ORDER BY version")]
            if versions != list(range(1, len(versions) + 1)) or len(versions) > len(MIGRATIONS):
                raise ValueError("Incompatible classroom schema")
            for version, sql in enumerate(MIGRATIONS, 1):
                if version > len(versions):
                    conn.execute(sql)
                    conn.execute(f"INSERT INTO kit_versions VALUES ({version})")
            if self.postgres:
                conn.execute("ALTER TABLE kit_work ENABLE ROW LEVEL SECURITY")

    def execute(self, conn, sql, params):
        return conn.execute(sql.replace("?", "%s") if self.postgres else sql, params)


@dataclass(frozen=True)
class Classroom:
    database: Database
    course: str
    reviewers: frozenset[Identity] = frozenset()

    def role(self, viewer: Identity | None) -> str:
        if viewer is None:
            return "anonymous"
        return "instructor" if viewer in self.reviewers else "learner"

    def mine(self, viewer: Identity):
        if viewer is None:
            raise PermissionError("Sign in to view submissions.")
        with self.database.transaction() as conn:
            return self.database.execute(
                conn,
                "SELECT work_id,item,version,answer,created FROM kit_work "
                "WHERE course=? AND issuer=? AND subject=? ORDER BY created DESC,work_id",
                (self.course, viewer.issuer, viewer.subject),
            ).fetchall()

    def review(self, viewer: Identity):
        if self.role(viewer) != "instructor":
            raise PermissionError("Instructor access required.")
        with self.database.transaction() as conn:
            return self.database.execute(
                conn,
                "SELECT issuer,subject,work_id,item,version,answer,created FROM kit_work "
                "WHERE course=? ORDER BY created DESC,work_id",
                (self.course,),
            ).fetchall()

    def submit(self, viewer: Identity, work_id: str, item: str, version: str, answer: str) -> bool:
        """Insert once. Repeat confirmations must match the complete original snapshot."""
        if viewer is None:
            raise PermissionError("Sign in to submit.")
        if not all(isinstance(value, str) and value.strip() for value in (work_id, item, version, answer)):
            raise ValueError("A submission needs an ID, question, version and answer.")
        key = (self.course, viewer.issuer, viewer.subject, work_id)
        snapshot = (item, version, answer)
        db = self.database
        with db.transaction() as conn:
            result = db.execute(
                conn,
                "INSERT INTO kit_work(course,issuer,subject,work_id,item,version,answer,created) "
                "VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(course,issuer,subject,work_id) DO NOTHING",
                (*key, *snapshot, datetime.now(UTC).isoformat()),
            )
            if result.rowcount:
                return True
            saved = db.execute(
                conn,
                "SELECT item,version,answer FROM kit_work WHERE course=? AND issuer=? AND subject=? AND work_id=?",
                key,
            ).fetchone()
            if saved != snapshot:
                raise ValueError("Conflicting submission ID")
            return False
