"""Compare two private, frozen course snapshots without emitting student records."""

import argparse
import csv
import hashlib
import json
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

from course_kit.static_site import chapters

TABLES = {
    "kit_work": "issuer,subject,work_id,item,version,answer,created",
    "kit_feedback": "issuer,subject,work_id,reviewer_issuer,reviewer_subject,grade,comment,created",
    "kit_progress": "issuer,subject,chapter,done",
}
HEADER = "issuer student cohort submission item version time grade feedback".split()


def gradebook(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, [])
        if header not in (HEADER, HEADER + ["answer"]):
            raise ValueError("Unexpected gradebook header")
        rows = {}
        for row in reader:
            key = tuple(row[i] for i in (0, 1, 3)) if len(row) == len(header) else ()
            if not key or not all(key) or key in rows:
                raise ValueError("Invalid or repeated gradebook entry")
            rows[key] = row
        return header, rows


def snapshot(folder, expected):
    course = folder / "course"
    course_id = json.loads((course / "content/course.json").read_text(encoding="utf-8"))["course_id"]
    if not isinstance(course_id, str) or not course_id.strip():
        raise ValueError("Missing course ID")
    inventory = {}
    for chapter, _ in chapters(course):
        key = (chapter.part_id, chapter.id)
        if key in inventory:
            raise ValueError("Duplicate chapter")
        inventory[key] = []
        for path in (chapter.video_path, chapter.caption_path, chapter.timing_path):
            if not path.is_file() or not path.stat().st_size:
                raise ValueError("Missing or empty media")
            with path.open("rb") as stream:
                inventory[key].append(hashlib.file_digest(stream, "sha256").digest())
    if not inventory or (expected is not None and len(inventory) != expected):
        raise ValueError("Unexpected chapter count")
    result = {"course": course_id, "order": list(inventory), "media": inventory}
    database = folder / "classroom.sqlite"
    for suffix in ("-wal", "-journal"):
        if (folder / (database.name + suffix)).exists():
            raise ValueError("Use a standalone backup")
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        integrity = db.execute("PRAGMA integrity_check").fetchall()
        if integrity != [("ok",)] or db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Invalid database")
        for table, columns in TABLES.items():
            rows = db.execute(f"SELECT {columns} FROM {table} WHERE course = ?", (course_id,))
            result[table] = Counter(rows)
    result["gradebook"] = gradebook(folder / "gradebook.csv")
    if len(result["gradebook"][1]) != sum(result["kit_work"].values()):
        raise ValueError("Export a complete gradebook for this course")
    return result


def compare(before, after, expected=None):
    if before.resolve() == after.resolve():
        raise ValueError("Choose distinct snapshots")
    left = snapshot(before, expected)
    right = snapshot(after, expected)
    return [name for name in left if left[name] != right[name]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--chapters", type=int)
    args = parser.parse_args()
    try:
        changed = compare(args.before, args.after, args.chapters)
    except (OSError, sqlite3.Error, csv.Error, KeyError, TypeError, ValueError, AttributeError):
        print("Invalid snapshot. Check course files, standalone SQLite backups, chapter count and full gradebooks.")
        return 2
    if changed:
        print("Differences in " + ", ".join(changed))
        return 1
    print("Chapter order, media, work, feedback, progress and gradebook match.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
