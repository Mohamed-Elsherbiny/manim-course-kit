"""``course-kit``: one command line for authoring a course.

Build a course from source material (needs the ``factory`` extra and the GitHub Copilot CLI):
    course-kit new MATERIALS [COURSE_DIR] [--lang en|fr]   scaffold + outline + first chapter, open the app
    course-kit revise "feedback"                           apply the author's feedback
    course-kit build [--limit N] [--quality final]         every remaining chapter and part (resumable)
    course-kit progress                                    factory state and report

Author by hand (run inside a course, or set COURSE_ROOT):
    course-kit check                                   environment report
    course-kit validate                                content checks (lessons, questions, narration, scenes)
    course-kit scripts [--part ID]                     readable narration scripts (content/<part>/narration/*_script.md)
    course-kit exercises check [--part ID] [--chapter ID]          solutions pass, starters fail (course environment)
    course-kit exercises notebooks [--part ID] [--out DIR] [--solutions]   Jupyter notebooks of the exercises
    course-kit narrate setup|status|lexicon|preview|generate ...
    course-kit render --part ID --chapter ID [--quality final]
    course-kit render --part ID --all [--quality final]
    course-kit package --part ID [--chapter ID] [--quality final]
    course-kit probe FILE | course-kit frames FILE T1 T2 ...
    course-kit tools list | describe NAME | run NAME [--arg KEY=VALUE ...] [--json] [--approve DIGEST]
    course-kit jobs list | show ID | log ID [STEP] | cancel ID | resume ID --approve DIGEST
    course-kit media plan | update [--part ID] [--chapter ID] [--quality Q] [--approve DIGEST]   incremental builds
    course-kit studio [--course DIR ...] [--port 8601] [--edit]   Course Studio, the authoring app

Every course command reads the course from ``content/course.json``.
"""

from __future__ import annotations

import argparse
import sys

from course_kit import (
    benchmark,
    canva_sync,
    check_cli,
    deploy_cli,
    distribution,
    editions,
    exercises_cli,
    handouts,
    jobs_cli,
    lesson_builder,
    media_cli,
    migrate,
    narrate_cli,
    quality,
    recovery,
    render_cli,
    static_site,
    storyboard,
    tools_cli,
    validate,
    visuals,
)
from course_kit.factory import commands as factory_commands
from course_kit.registry import available_parts, parts_if_in_course
from course_kit.studio import launch as studio_launch


def cmd_scripts(args) -> int:
    from course_kit.scripts_md import write_scripts

    for part_id in [args.part] if args.part else list(available_parts()):
        for p in write_scripts(part_id):
            print(p)
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="course-kit", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="command", required=True)
    factory_commands.add_parsers(sub)
    check_cli.add_parsers(sub)
    deploy_cli.add_parsers(sub)
    visuals.add_parsers(sub)
    canva_sync.add_parsers(sub)
    storyboard.add_parsers(sub)
    benchmark.add_parsers(sub)
    quality.add_parsers(sub)
    recovery.add_parsers(sub)
    migrate.add_parsers(sub)
    handouts.add_parsers(sub)
    editions.add_parsers(sub)
    distribution.add_parsers(sub)
    validate.add_parsers(sub)
    p = sub.add_parser("scripts", help="write readable narration scripts from the content JSON")
    p.add_argument("--part", choices=parts_if_in_course() or None, help="default: every part")
    p.set_defaults(func=cmd_scripts)
    exercises_cli.add_parsers(sub)
    narrate_cli.add_parsers(sub)
    render_cli.add_parsers(sub)
    tools_cli.add_parsers(sub)
    jobs_cli.add_parsers(sub)
    media_cli.add_parsers(sub)
    studio_launch.add_parsers(sub)
    lesson_builder.add_parsers(sub)
    static_site.add_parsers(sub)
    return ap


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        # Phoneme markup and typographic characters must not crash legacy Windows consoles.
        stream.reconfigure(errors="backslashreplace")
    args = build_parser().parse_args(sys.argv[1:] if argv is None else argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
