"""Make the implicit 0.3 course schema explicit without changing lesson data."""

import hashlib
import json
from pathlib import Path

from course_kit._atomic import write_bytes_atomic
from course_kit.registry import COURSE_FILE, cache_clear, project_root


def explicit(raw):
    data = json.loads(raw)
    if not isinstance(data, dict) or not data.get("course_id") or not data.get("parts"):
        raise ValueError("Invalid course manifest")
    version = data.get("schema_version", 1)
    if type(version) is not int or version != 1:
        raise ValueError("Only implicit or explicit schema 1 is supported")
    if "schema_version" in data:
        return raw
    data["schema_version"] = 1
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()


def migrate(root, backup=None, restore=False, approve=None):
    path = root / COURSE_FILE
    if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("Expected a course-local manifest")
    current = path.read_bytes()
    if restore:
        if not backup:
            raise ValueError("Supply the original backup")
        desired = backup.read_bytes()
        if explicit(desired) != current:
            raise ValueError("Course changed since migration. Reconcile edits first.")
    else:
        desired = explicit(current)
    if desired == current:
        print("No changes needed")
        return None
    token = hashlib.sha256(current + b"\0" + desired).hexdigest()
    print("Restore original manifest" if restore else "Declare content schema 1 in content/course.json", token)
    if approve is None:
        return token
    if token != approve or path.read_bytes() != current:
        raise ValueError("Stale migration plan")
    if not restore:
        if not backup or backup.resolve().is_relative_to(root.resolve()):
            raise ValueError("Choose a new backup outside the course")
        with backup.open("xb") as f:
            f.write(current)
        if backup.read_bytes() != current:
            raise ValueError("Incomplete backup")
    write_bytes_atomic(path, desired)
    cache_clear()
    return token


def command(args):
    migrate(project_root(), args.backup, args.restore, args.approve)
    return 0


def add_parsers(sub):
    p = sub.add_parser("migrate", help="Preview a manifest upgrade or rollback")
    p.add_argument("--backup", type=Path)
    p.add_argument("--restore", action="store_true")
    p.add_argument("--approve")
    p.set_defaults(func=command)
