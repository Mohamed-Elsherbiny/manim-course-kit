"""Locate one value in JSON text without re-serializing the document (standard library only).

Change proposals replace the bytes of a single value (or append one object member), so a
hand-formatted content file keeps its layout, key order, line endings and every other value byte
for byte.
"""

from __future__ import annotations

import json
import re
from json.decoder import WHITESPACE, scanstring
from json.scanner import make_scanner

_scan_once = make_scanner(json.JSONDecoder())


def _ws(text: str, i: int) -> int:
    return WHITESPACE.match(text, i).end()


def _skip(text: str, i: int) -> int:
    try:
        return _scan_once(text, i)[1]
    except StopIteration as exc:
        raise ValueError(f"invalid JSON value at character {i}") from exc


def _expect(text: str, i: int, char: str) -> None:
    if text[i : i + 1] != char:
        raise ValueError(f"expected {char!r} at character {i}")


def _walk(text: str, i: int, path: tuple) -> tuple[int, tuple[int, int] | None]:
    """Parse the value starting at ``i``; return its end and the span of ``path`` inside it.

    As in :func:`json.loads`, the last of duplicate object keys wins.
    """
    if not path:
        end = _skip(text, i)
        return end, (i, end)
    head, rest = path[0], path[1:]
    opener, closer = ("{", "}") if isinstance(head, str) else ("[", "]")
    if text[i : i + 1] != opener:
        return _skip(text, i), None
    span, index = None, 0
    i = _ws(text, i + 1)
    if text[i : i + 1] == closer:
        return i + 1, None
    while True:
        if opener == "{":
            _expect(text, i, '"')
            key, i = scanstring(text, i + 1)
            i = _ws(text, i)
            _expect(text, i, ":")
            i = _ws(text, i + 1)
            match = key == head
        else:
            match = index == head
            index += 1
        if match:
            i, span = _walk(text, i, rest)
        else:
            i = _skip(text, i)
        i = _ws(text, i)
        if text[i : i + 1] == ",":
            i = _ws(text, i + 1)
            continue
        _expect(text, i, closer)
        return i + 1, span


def value_span(text: str, path: tuple[str | int, ...]) -> tuple[int, int]:
    """Character span ``(start, end)`` of the JSON value at ``path`` (object keys and list indexes).

    ``KeyError`` when the path does not exist, ``ValueError`` when the text is not valid JSON there.
    """
    end, span = _walk(text, _ws(text, 0), tuple(path))
    if _ws(text, end) != len(text):
        raise ValueError("extra data after the JSON document")
    if span is None:
        raise KeyError(path)
    return span


def newline_of(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


def _indent_at(text: str, i: int) -> str:
    line_start = text.rfind("\n", 0, i) + 1
    return re.match(r"[ \t]*", text[line_start:]).group()


def format_like(value: object, text: str, start: int, end: int) -> str:
    """``value`` as JSON laid out like the value it replaces at ``text[start:end]``: on one line when
    that value was (or ``value`` is a scalar or empty), otherwise indented like the original."""
    original = text[start:end]
    if "\n" not in original or not isinstance(value, list | dict) or not value:
        return json.dumps(value, ensure_ascii=False)
    base = _indent_at(text, start)
    inner = re.match(r"[ \t]*", original.split("\n", 1)[1]).group()
    unit = inner[len(base) :] if inner.startswith(base) and len(inner) > len(base) else "  "
    return json.dumps(value, ensure_ascii=False, indent=unit).replace("\n", newline_of(text) + base)


def insert_member(text: str, path: tuple[str | int, ...], key: str, value: str) -> str:
    """``text`` with ``"key": value`` (``value`` already JSON) appended to the object at ``path``,
    on a new line with the members' indentation when the object spans several lines."""
    start, end = value_span(text, path)
    if text[start] != "{":
        raise ValueError(f"the value at {path!r} is not an object")
    close = end - 1
    member = f"{json.dumps(key, ensure_ascii=False)}: {value}"
    if not text[start + 1 : close].strip():
        return text[: start + 1] + member + text[close:]
    last = close
    while text[last - 1] in " \t\r\n":
        last -= 1
    if "\n" in text[start:close]:
        separator = "," + newline_of(text) + _indent_at(text, last)
    else:
        separator = ", "
    return text[:last] + separator + member + text[last:]
