"""One-way import from a read-only reference snapshot into a separate classroom database."""

from datetime import UTC, datetime

from .service import Database


def _utc(value):
    timestamp = datetime.fromisoformat(value) if isinstance(value, str) else value
    if timestamp.tzinfo is None:
        raise ValueError("A submission timestamp is missing its time zone.")
    return timestamp.astimezone(UTC).isoformat()


def import_course(source: Database, target: Database, course: str, *, dry_run=True) -> tuple[int, int]:
    """Return work and feedback counts. Reject a populated target course and roll back on error."""
    if source.location == target.location or not course.strip():
        raise ValueError("Choose distinct databases and a course ID.")
    query = """
        SELECT s.student_issuer, s.student_subject, s.submission_id, s.part_id, s.chapter_id,
               s.item_kind, s.item_id, s.activity_version, s.answer_text, s.source_code,
               s.submitted_at, f.comment, f.reviewer, f.reviewed_at
        FROM submissions s LEFT JOIN feedback f ON f.submission_id=s.submission_id
        WHERE s.course_id=?
    """
    work_count = feedback_count = 0
    with source.transaction() as old, target.transaction(migration=True) as new:
        if target.execute(new, "SELECT 1 FROM kit_work WHERE course=? LIMIT 1", (course,)).fetchone():
            raise ValueError("Use an empty target course for import.")
        for row in source.execute(old, query, (course,)):
            (
                issuer,
                subject,
                work,
                part,
                chapter,
                kind,
                item,
                version,
                text,
                code,
                created,
                comment,
                reviewer,
                reviewed,
            ) = row
            if kind == "code" and item.startswith("code:") and code is not None:
                suffix = "code/" + item.removeprefix("code:")
                answer = code
            elif kind == "reflection" and text is not None:
                suffix = "reflection"
                answer = text
            else:
                raise ValueError("Unsupported legacy submission. Check item identifiers and answer fields.")
            key = (course, issuer, subject, str(work))
            values = (*key, f"{part}/{chapter}/{suffix}", version, answer, _utc(created))
            if not dry_run:
                target.execute(new, "INSERT INTO kit_work VALUES (?,?,?,?,?,?,?,?)", values)
            work_count += 1
            if comment is not None:
                note = (*key, "legacy", reviewer, "", comment, _utc(reviewed))
                if not dry_run:
                    target.execute(new, "INSERT INTO kit_feedback VALUES (?,?,?,?,?,?,?,?,?)", note)
                feedback_count += 1
    return work_count, feedback_count
