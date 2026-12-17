"""Course-scoped authorization and transactional storage for learner work."""

import csv
import io
import sqlite3
from collections.abc import Callable, Mapping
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
    """CREATE TABLE kit_feedback (
        course TEXT NOT NULL, issuer TEXT NOT NULL, subject TEXT NOT NULL,
        work_id TEXT NOT NULL, reviewer_issuer TEXT NOT NULL, reviewer_subject TEXT NOT NULL,
        grade TEXT NOT NULL, comment TEXT NOT NULL, created TEXT NOT NULL,
        FOREIGN KEY(course,issuer,subject,work_id) REFERENCES kit_work(course,issuer,subject,work_id)
    )""",
    """CREATE TABLE kit_progress (
        course TEXT NOT NULL, issuer TEXT NOT NULL, subject TEXT NOT NULL,
        chapter TEXT NOT NULL, done INTEGER NOT NULL,
        PRIMARY KEY(course,issuer,subject,chapter)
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

    @staticmethod
    def _version(conn) -> int:
        versions = [row[0] for row in conn.execute("SELECT version FROM kit_versions ORDER BY version")]
        if versions != list(range(1, len(versions) + 1)) or len(versions) > len(MIGRATIONS):
            raise ValueError("Incompatible classroom schema")
        return len(versions)

    def pending(self) -> list[int]:
        """Inspect the version ledger without initializing a missing database."""
        current = 0
        if self.postgres or Path(self.location).exists():
            with self.transaction() as conn:
                query = (
                    "SELECT to_regclass('kit_versions')"
                    if self.postgres
                    else "SELECT name FROM sqlite_master WHERE type='table' AND name='kit_versions'"
                )
                row = conn.execute(query).fetchone()
                if row and row[0]:
                    current = self._version(conn)
        return list(range(current + 1, len(MIGRATIONS) + 1))

    def migrate(self):
        """Apply pending migrations atomically under a database lock."""
        with self.transaction(migration=True) as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS kit_versions (version INTEGER PRIMARY KEY)")
            if self.postgres:
                conn.execute("ALTER TABLE kit_versions ENABLE ROW LEVEL SECURITY")
            current = self._version(conn)
            for version, sql in enumerate(MIGRATIONS, 1):
                if version > current:
                    conn.execute(sql)
                    conn.execute(f"INSERT INTO kit_versions VALUES ({version})")
            if self.postgres:
                conn.execute("ALTER TABLE kit_work ENABLE ROW LEVEL SECURITY")
                conn.execute("ALTER TABLE kit_feedback ENABLE ROW LEVEL SECURITY")
                conn.execute("ALTER TABLE kit_progress ENABLE ROW LEVEL SECURITY")

    def execute(self, conn, sql, params):
        return conn.execute(sql.replace("?", "%s") if self.postgres else sql, params)


@dataclass(frozen=True)
class Classroom:
    database: Database
    course: str
    reviewers: frozenset[Identity] = frozenset()

    cohorts: Mapping[Identity, str] = field(default_factory=dict)
    deadlines: Mapping[str, datetime] = field(default_factory=dict)
    rubrics: Mapping[str, list[str]] = field(default_factory=dict)

    suggestions: Mapping[str, Callable[[str], str]] = field(default_factory=dict)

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
            deadline = self.deadlines.get(item)
            if deadline and datetime.now(UTC) > deadline:
                previous = db.execute(
                    conn,
                    "SELECT item,version,answer FROM kit_work WHERE course=? AND issuer=? AND subject=? AND work_id=?",
                    key,
                ).fetchone()
                if previous == snapshot:
                    return False
                raise TimeoutError("The submission deadline has passed.")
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

    def add_feedback(self, viewer, owner, work_id, grade, comment):
        if self.role(viewer) != "instructor":
            raise PermissionError("Instructor access required.")
        if not comment.strip():
            raise ValueError("Please enter feedback.")
        key = (self.course, owner.issuer, owner.subject, work_id)
        db = self.database
        with db.transaction() as conn:
            row = db.execute(
                conn, "SELECT item FROM kit_work WHERE course=? AND issuer=? AND subject=? AND work_id=?", key
            ).fetchone()
            if not row:
                raise ValueError("Unknown submission.")
            rubric = self.rubrics.get(row[0])
            if rubric and grade not in rubric:
                raise ValueError("Choose a grade from the rubric.")
            db.execute(
                conn,
                "INSERT INTO kit_feedback VALUES (?,?,?,?,?,?,?,?,?)",
                (*key, viewer.issuer, viewer.subject, grade, comment, datetime.now(UTC).isoformat()),
            )

    def feedback(self, viewer, *, all_students=False):
        if viewer is None or (all_students and self.role(viewer) != "instructor"):
            raise PermissionError("Access denied.")
        query = "SELECT issuer,subject,work_id,grade,comment,created FROM kit_feedback WHERE course=?"
        params = [self.course]
        if not all_students:
            query += " AND issuer=? AND subject=?"
            params.extend([viewer.issuer, viewer.subject])
        history = {}
        with self.database.transaction() as conn:
            for issuer, subject, work, grade, comment, created in self.database.execute(
                conn, query + " ORDER BY created", params
            ):
                history.setdefault((Identity(issuer, subject), work), []).append((grade, comment, created))
        return history

    def gradebook(self, viewer, *, include_answers=False):
        history = self.feedback(viewer, all_students=True)
        output = io.StringIO(newline="")
        writer = csv.writer(output, quoting=csv.QUOTE_ALL)
        header = ["issuer", "student", "cohort", "submission", "item", "version", "time", "grade", "feedback"]
        writer.writerow(header + (["answer"] if include_answers else []))
        for issuer, subject, work, item, version, answer, created in self.review(viewer):
            student = Identity(issuer, subject)
            notes = history.get((student, work))
            grade, comment = notes[-1][:2] if notes else ("", "")
            fields = [issuer, subject, self.cohorts.get(student, ""), work, item, version, created, grade, comment]
            if include_answers:
                fields.append(answer)
            writer.writerow(
                [
                    "'" + v if v.lstrip().startswith(("=", "+", "-", "@")) or v.startswith(("\t", "\r", "\n")) else v
                    for v in fields
                ]
            )
        return output.getvalue()

    def progress(self, viewer):
        if viewer is None:
            raise PermissionError("Sign in to load progress.")
        with self.database.transaction() as conn:
            rows = self.database.execute(
                conn,
                "SELECT chapter,done FROM kit_progress WHERE course=? AND issuer=? AND subject=?",
                (self.course, viewer.issuer, viewer.subject),
            )
            return {key: bool(done) for key, done in rows}

    def save_progress(self, viewer, chapter, done):
        if viewer is None:
            raise PermissionError("Sign in to save progress.")
        with self.database.transaction() as conn:
            self.database.execute(
                conn,
                "INSERT INTO kit_progress VALUES(?,?,?,?,?) "
                "ON CONFLICT(course,issuer,subject,chapter) DO UPDATE SET done=excluded.done",
                (self.course, viewer.issuer, viewer.subject, chapter, int(done)),
            )
