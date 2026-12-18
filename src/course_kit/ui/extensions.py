"""Optional course UI callbacks, scoped to one Streamlit script run."""

from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass

from course_kit.registry import ChapterSpec, CourseSpec, PartSpec


@dataclass(frozen=True, kw_only=True)
class AppHooks:
    """Supply callbacks to run(render_lab, hooks=...). All callbacks are optional.

    account_page(course) draws account controls and returns True if it rendered a page.
    editor(course, chapter, exercise, **kwargs) replaces the standard code runner.
    after_exercise runs after the editor event and built-in feedback have been processed.
    after_chapter runs after the steps of an accessible chapter, before completion controls.
    """

    progress: Callable[[CourseSpec], None] | None = None
    account_page: Callable[[CourseSpec], bool] | None = None
    editor: Callable[..., dict | None] | None = None
    after_exercise: Callable[[CourseSpec, ChapterSpec, dict], None] | None = None
    after_chapter: Callable[[PartSpec, ChapterSpec], None] | None = None


_DEFAULT_HOOKS = AppHooks()
_hooks = ContextVar("course_hooks", default=_DEFAULT_HOOKS)
_lab: ContextVar[Callable[[str], None] | None] = ContextVar("course_lab", default=None)
