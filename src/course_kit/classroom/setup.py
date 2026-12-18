"""Check private classroom settings and initialize storage on explicit request."""

import tomllib
from pathlib import Path
from urllib.parse import urlsplit

from course_kit.registry import load_course

from .service import Database


class SettingError(ValueError):
    """A fixed setting name safe to disclose."""


def _required(section, key):
    value = section.get(key)
    if not isinstance(value, str) or not value.strip() or value.lower().startswith(("replace_", "replace-")):
        raise SettingError(key)
    return value


def settings(root: Path, url: str | None) -> Database:
    """Validate the kit's classroom configuration for this course without authenticating."""
    with (root / ".streamlit/secrets.toml").open("rb") as stream:
        config = tomllib.load(stream)
    room = config["classroom"]
    provider = None
    if "email_codes" in room:
        from .email_codes import EmailCodes

        codes = room["email_codes"]
        provider = EmailCodes(_required(codes, "project"), _required(codes, "publishable_key"))
    else:
        auth = config["auth"]
        for field in ("client_id", "client_secret", "cookie_secret"):
            _required(auth, field)
        if not _required(auth, "server_metadata_url").startswith("https://"):
            raise SettingError("server_metadata_url")
        callback = _required(auth, "redirect_uri")
        if callback != (url or "http://localhost:8501") + "/oauth2callback":
            raise SettingError("redirect_uri")
    reviewers = room["reviewers"][load_course(root).course_id]
    if not isinstance(reviewers, list) or not reviewers:
        raise SettingError("reviewers")
    for reviewer in reviewers:
        _required(reviewer, "issuer")
        _required(reviewer, "subject")
    if provider and not any(r["issuer"] == provider.issuer for r in reviewers):
        raise SettingError("reviewer issuer")
    location = _required(room, "database_url")
    db = Database(location)
    if db.postgres:
        if not urlsplit(location).hostname:
            raise SettingError("database_url")
    elif url or not Path(location).is_absolute() or Path(location).resolve().is_relative_to(root.resolve()):
        raise SettingError("database_url")
    return db


def configure(root: Path, url: str | None, apply: bool) -> int:
    try:
        db = settings(root, url)
    except SettingError as error:
        print(f"Check {error} in .streamlit/secrets.toml.")
        return 1
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        print("Check .streamlit/secrets.toml, auth callback, database URL and course reviewers. See docs/classroom.md.")
        return 1
    try:
        pending = db.pending()
        print("PostgreSQL" if db.postgres else "SQLite", "pending versions", pending)
        if not pending:
            print("Classroom schema is current.")
        elif not apply:
            print("Preview only. Back up the database, then repeat with --apply.")
        else:
            db.migrate()
            if db.pending():
                print("Check the migration ledger before retrying.")
                return 1
            print("Classroom schema initialized.")
    except Exception:
        # Driver messages can include private connection parameters.
        print("Database check failed. Verify the classroom extra, connection, permissions and schema versions.")
        return 1
    return 0
