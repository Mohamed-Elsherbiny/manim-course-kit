"""``course-kit exercises check | notebooks``: coding exercises outside the app.

course-kit exercises check [--part ID] [--chapter ID]
    run every exercise's solution (it must pass its tests) and starter (it must fail one) in
    the course environment; exit 1 when an exercise is not sound.
course-kit exercises notebooks [--part ID] [--out DIR] [--solutions]
    write one Jupyter notebook per chapter with exercises (default folder: notebooks/<part>/).
"""

from __future__ import annotations

from pathlib import Path

from course_kit._atomic import write_text_atomic
from course_kit.registry import available_parts, load_part, parts_if_in_course, project_root


def _chapters(args):
    for part_id in [args.part] if args.part else list(available_parts()):
        for ch in load_part(part_id).chapters:
            if ch.exercises and (not getattr(args, "chapter", None) or ch.id == args.chapter):
                yield part_id, ch


def cmd_check(args) -> int:
    from course_kit.exercises import check

    root, problems, count = project_root(), [], 0
    for _, ch in _chapters(args):
        for result in check(root, ch):
            count += 1
            found = result.problems()
            problems += found
            print(f"{'ok  ' if result.ok else 'FAIL'} {ch.id} {result.exercise_id}")
    for p in problems:
        print(p)
    print(f"{count} exercise(s), {len(problems)} problem(s)")
    return 1 if problems else 0


def cmd_notebooks(args) -> int:
    from course_kit.exercises import notebook_text
    from course_kit.ui.i18n import table

    root = project_root()
    out = Path(args.out) if args.out else root / "notebooks"
    for part_id, ch in _chapters(args):
        suffix = "_solutions" if args.solutions else ""
        path = out / part_id / f"{ch.id}{suffix}.ipynb"
        path.parent.mkdir(parents=True, exist_ok=True)
        write_text_atomic(path, notebook_text(root, ch, table(), solutions=args.solutions), newline="\n")
        print(path)
    return 0


def add_parsers(sub) -> None:
    p = sub.add_parser("exercises", help="check coding exercises or export them as Jupyter notebooks")
    actions = p.add_subparsers(dest="action", required=True)
    c = actions.add_parser("check", help="every solution passes its tests and every starter fails one")
    c.add_argument("--part", choices=parts_if_in_course() or None, help="default: every part")
    c.add_argument("--chapter", help="one chapter id")
    c.set_defaults(func=cmd_check)
    n = actions.add_parser("notebooks", help="one Jupyter notebook per chapter with exercises")
    n.add_argument("--part", choices=parts_if_in_course() or None, help="default: every part")
    n.add_argument("--out", help="output folder (default: notebooks/ in the course)")
    n.add_argument("--solutions", action="store_true", help="fill the code cells with the solutions")
    n.set_defaults(func=cmd_notebooks)
