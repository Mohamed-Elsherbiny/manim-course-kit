"""Audit a prepared narration preview in a fresh Python process. Not a network sandbox."""

import argparse
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

EVENTS = {
    "socket.getaddrinfo",
    "socket.gethostbyname",
    "socket.gethostbyaddr",
    "socket.getnameinfo",
    "socket.connect",
    "socket.sendto",
    "socket.sendmsg",
}


def audit(action, marker):
    """Run only in a disposable process. The audit hook lasts until interpreter exit."""
    attempts = set()

    def guard(event, args):
        if event in EVENTS:
            if event not in attempts:
                attempts.add(event)
                with marker.open("a", encoding="ascii") as stream:
                    stream.write(event + "\n")
            raise OSError("Network operation disabled during the narration diagnostic")

    sys.addaudithook(guard)
    return action()


def preview():
    from course_kit.cli import main

    return main(["narrate", "preview"])


def check(course, timeout):
    if not (course / "content/course.json").is_file():
        print("Select a prepared course directory.")
        return 2
    env = dict(os.environ, COURSE_ROOT=str(course.resolve()))
    with TemporaryDirectory() as tmp:
        marker = Path(tmp).resolve() / "events"
        try:
            result = subprocess.run(
                [sys.executable, Path(__file__).resolve(), "--worker", marker],
                env=env,
                cwd=course,
                timeout=timeout,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except (subprocess.TimeoutExpired, OSError):
            result = None
        if marker.exists():
            events = sorted(EVENTS.intersection(marker.read_text(encoding="ascii").splitlines()))
            print("Blocked Python network calls:", ", ".join(events))
            return 1
        if result is None or result.returncode:
            print("Preview failed or timed out. Check installed narration dependencies and cached assets.")
            return 2
        print("Preview completed without an observed Python network call.")
        return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("course", type=Path, nargs="?", default=Path.cwd())
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        return audit(preview, args.worker)
    if args.timeout < 1:
        parser.error("Choose a positive timeout in seconds.")
    return check(args.course, args.timeout)


if __name__ == "__main__":
    raise SystemExit(main())
