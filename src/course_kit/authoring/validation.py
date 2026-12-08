"""Structured validation: the checks of ``course-kit validate`` as :class:`Diagnostic` records."""

from __future__ import annotations

from course_kit.authoring.model import Diagnostic, ValidationReport
from course_kit.authoring.project import Root, course_root


def validate_project(root: Root) -> ValidationReport:
    """Run :func:`course_kit.validate.course_problems` for an explicit root.

    The messages, their order and the summary line (:meth:`ValidationReport.lines`) are what
    ``course-kit validate`` prints. Every problem is an error (the command exits 1). Unloadable
    content is reported, not raised. Like the command, this clears the registry caches.
    """
    from course_kit.validate import course_problems

    root = course_root(root)
    diagnostics = tuple(
        Diagnostic("error", p.message, p.file, p.part_id, p.chapter_id, p.field) for p in course_problems(root)
    )
    return ValidationReport(root, diagnostics)
