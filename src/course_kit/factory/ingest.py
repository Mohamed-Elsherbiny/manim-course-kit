"""Material ingestion: the author's files become Markdown that an agent can read.

``ingest(materials, course)`` copies every file to ``sources/raw/`` (kept out of Git), converts it
to ``sources/md/<relative path>.md`` and extracts pictures to ``sources/images/``:

* PowerPoint, Word, Excel, PDF and HTML are converted with markitdown; files markitdown cannot
  open (protected by a sensitivity label / IRM, or legacy ``.ppt``/``.doc``) are read through
  Office itself on Windows, which also exports every slide as a picture;
* notebooks keep their markdown, code and outputs (text results, errors and figures);
* CSV/TSV data become a summary (size, first rows, column ranges); the full file stays in
  ``sources/raw/`` for activities that want to reuse it;
* LaTeX, Markdown, text and source code are copied as text (code inside a fenced block);
* ZIP archives are unpacked and their files ingested; identical files are listed once;
* images are copied; videos, audio and other binaries are listed as skipped.

``sources/raw/`` and ``sources/images/`` stay out of Git (they can be rebuilt from the material);
``sources/index.json`` records every file and ``sources/digest.md`` is a one-page table of contents
for the agent. Re-running is incremental: a file whose content and converter did not change is not
converted again; failed files are always retried.
"""

from __future__ import annotations

import base64
import csv
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import zipfile
from dataclasses import asdict, dataclass, field
from importlib import resources
from pathlib import Path

CONVERTER_VERSION = 3
MARKITDOWN = {".pptx", ".docx", ".xlsx", ".xls", ".pdf", ".html", ".htm", ".epub"}
# Office files that Office itself can read when markitdown cannot (protected or legacy formats).
OFFICE_COM = {".pptx", ".ppt", ".pptm", ".ppsx", ".pps", ".docx", ".doc", ".docm", ".rtf"}
NOTEBOOKS = {".ipynb"}
TABLES = {".csv": ",", ".tsv": "\t"}
TEXT = {".md", ".markdown", ".txt", ".rst", ".tex", ".sty", ".bib"}
CODE = {
    ".py": "python",
    ".m": "matlab",
    ".jl": "julia",
    ".r": "r",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".hpp": "cpp",
    ".js": "javascript",
    ".ts": "typescript",
    ".java": "java",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".sh": "bash",
    ".ps1": "powershell",
}
IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".bmp", ".webp", ".tif", ".tiff", ".emf", ".wmf"}
MEDIA = {".mov", ".mp4", ".avi", ".mkv", ".wmv", ".m4v", ".webm", ".mp3", ".wav", ".m4a", ".ogg"}
ARCHIVES = {".zip"}
# Office files are ZIP archives; their embedded pictures live under these folders.
EMBEDDED_MEDIA = {".pptx": "ppt/media/", ".docx": "word/media/", ".xlsx": "xl/media/"}
OLE_MAGIC = bytes.fromhex("D0CF11E0A1B11AE1")  # encrypted Office files and legacy .ppt/.doc/.xls
IGNORED_NAMES = {".ds_store", "thumbs.db", "desktop.ini"}
IGNORED_DIRS = {"__pycache__", "node_modules", "__MACOSX", ".ipynb_checkpoints"}
BRIEF_NAMES = ("brief.md", "course_brief.md", "brief.txt")
MAX_HEADINGS = 40
MAX_OUTPUT_CHARS = 1500
TABLE_PREVIEW_ROWS = 8
MAX_UNZIPPED_BYTES = 500 * 1024 * 1024
# Pictures the agent cannot view (vector metafiles) or that are too large to be useful are not extracted.
UNVIEWABLE_IMAGES = {".emf", ".wmf", ".tif", ".tiff"}
MAX_PICTURE_BYTES = 20 * 1024 * 1024
OFFICE_TIMEOUT_S = 900
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


@dataclass
class SourceFile:
    path: str  # relative to the materials folder (ZIP members: archive.zip/member), POSIX style
    kind: str  # converted | notebook | table | text | code | image | archive | duplicate | skipped | failed
    sha256: str
    bytes: int
    markdown: str = ""  # sources/md/... relative to the course (empty when nothing was converted)
    title: str = ""
    headings: list[str] = field(default_factory=list)
    chars: int = 0
    images: list[str] = field(default_factory=list)
    note: str = ""
    converter: int = CONVERTER_VERSION


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _read_text(path: Path) -> str:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_bytes().decode("utf-8", errors="replace")


def _latex_headings(text: str) -> list[str]:
    pattern = r"\\(?:part|chapter|section|subsection|frametitle|title)\*?\s*(?:\[[^\]]*\])?\{([^{}]+)\}"
    return [m.strip() for m in re.findall(pattern, text)]


def _md_headings(text: str) -> list[str]:
    return [m.strip() for m in re.findall(r"^#{1,4}\s+(.+?)\s*#*\s*$", text, flags=re.M)]


def _is_ole(path: Path) -> bool:
    with path.open("rb") as f:
        return f.read(8) == OLE_MAGIC


def _shorten(text: str, limit: int = MAX_OUTPUT_CHARS) -> str:
    if len(text) <= limit:
        return text
    half = limit // 2
    return f"{text[:half]}\n… ({len(text) - limit} characters omitted) …\n{text[-half:]}"


# --------------------------------------------------------------------------- converters


def _convert_markitdown(path: Path) -> str:
    try:
        from markitdown import MarkItDown
    except ImportError as exc:  # pragma: no cover - depends on the installed extra
        raise RuntimeError("markitdown is missing: install course-kit with the 'factory' extra") from exc
    return MarkItDown(enable_plugins=False).convert(str(path)).text_content or ""


def _convert_office(path: Path, images: Path | None, course: Path) -> str:
    """Read an Office file through Office (COM automation, Windows only)."""
    if sys.platform != "win32":
        raise RuntimeError("protected or legacy Office file: save an unprotected .pptx/.docx copy to convert it")
    script = Path(str(resources.files("course_kit.factory").joinpath("office_export.ps1")))
    out = path.with_name(path.name + ".office.md")
    cmd = ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(script)]
    cmd += ["-Path", str(path), "-Out", str(out)]
    if images is not None:
        cmd += ["-Images", str(images)]
    proc = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=OFFICE_TIMEOUT_S)
    if proc.returncode != 0 or not out.exists():
        message = (proc.stderr or proc.stdout).strip().splitlines()
        raise RuntimeError("Office could not open the file: " + (message[0] if message else "unknown error"))
    text = out.read_text(encoding="utf-8")
    out.unlink()
    if images is not None:
        text = text.replace(str(images) + "\\", images.relative_to(course).as_posix() + "/")
    return text


def _notebook(path: Path, images: Path, course: Path) -> tuple[str, list[Path]]:
    """Markdown cells, code cells and their outputs; figures are saved as image files."""
    nb = json.loads(_read_text(path))
    meta = nb.get("metadata", {})
    lang = meta.get("kernelspec", {}).get("language") or meta.get("language_info", {}).get("name") or "python"
    cells = nb.get("cells") or [c for ws in nb.get("worksheets", []) for c in ws.get("cells", [])]

    def join(value) -> str:
        return "".join(value) if isinstance(value, list) else str(value or "")

    parts: list[str] = [f"<!-- Notebook: {len(cells)} cells -->"]
    saved: list[Path] = []
    for i, cell in enumerate(cells, start=1):
        source = join(cell.get("source", "")).strip()
        kind = cell.get("cell_type")
        if kind == "markdown" and source:
            parts.append(source)
        elif kind == "raw" and source:
            parts.append(f"```text\n{source}\n```")
        elif kind == "code":
            if source:
                parts.append(f"```{lang}\n{source}\n```")
            for k, output in enumerate(cell.get("outputs", []), start=1):
                otype, text = output.get("output_type"), ""
                if otype == "stream":
                    text = join(output.get("text", ""))
                elif otype == "error":
                    text = f"{output.get('ename', 'Error')}: {output.get('evalue', '')}"
                elif otype in {"execute_result", "display_data", "pyout"}:
                    data = output.get("data", output)
                    figure = None
                    for mime, ext in (("image/png", ".png"), ("image/jpeg", ".jpg"), ("image/svg+xml", ".svg")):
                        if mime in data:
                            figure = images / f"cell{i:03d}_{k}{ext}"
                            figure.parent.mkdir(parents=True, exist_ok=True)
                            payload = join(data[mime])
                            if ext == ".svg":
                                figure.write_text(payload, encoding="utf-8")
                            else:
                                figure.write_bytes(base64.b64decode(payload))
                            saved.append(figure)
                            parts.append(f"Output figure: `{figure.relative_to(course).as_posix()}`")
                            break
                    if figure is None:
                        text = join(data.get("text/markdown") or data.get("text/plain") or "")
                text = ANSI.sub("", text).strip()
                if text:
                    parts.append("Output:\n```text\n" + _shorten(text) + "\n```")
    return "\n\n".join(parts) + "\n", saved


def _number(value: str) -> float | None:
    try:
        x = float(value)
    except ValueError:
        return None
    return x if math.isfinite(x) else None


def _table_summary(path: Path, rel: str, delimiter: str) -> str:
    """Shape, first rows and numeric column ranges of a delimited data file (streamed)."""
    text_head = _read_text(path)[:8192]
    try:
        delimiter = csv.Sniffer().sniff(text_head, delimiters=",;\t|").delimiter
    except csv.Error:
        pass
    with path.open(encoding="utf-8-sig", errors="replace", newline="") as f:
        reader = csv.reader(f, delimiter=delimiter)
        header = next(reader, [])
        preview, n_rows = [], 0
        stats: dict[int, list[float]] = {}  # column -> [min, max, sum, count]
        for row in reader:
            n_rows += 1
            if len(preview) < TABLE_PREVIEW_ROWS:
                preview.append(row)
            for j, cell in enumerate(row):
                x = _number(cell)
                if x is not None:
                    s = stats.setdefault(j, [x, x, 0.0, 0])
                    s[0], s[1], s[2], s[3] = min(s[0], x), max(s[1], x), s[2] + x, s[3] + 1
    cols = max([len(header), *(len(r) for r in preview)] or [0])
    names = [h.strip() or f"column {j + 1}" for j, h in enumerate(header)] + [
        f"column {j + 1}" for j in range(len(header), cols)
    ]
    lines = [
        f"# {rel}",
        "",
        f"Data table: {n_rows:,} rows × {cols} columns. Full file: `sources/raw/{rel}`.",
        "",
        "| " + " | ".join(names) + " |",
        "|" + "---|" * cols,
    ]
    lines += ["| " + " | ".join(r + [""] * (cols - len(r))) + " |" for r in preview]
    numeric = [(names[j], s) for j, s in sorted(stats.items()) if s[3] >= max(1, n_rows // 2) and j < cols]
    if numeric:
        lines += ["", "Numeric columns (min … max, mean):", ""]
        lines += [f"- {name}: {s[0]:.6g} … {s[1]:.6g}, mean {s[2] / s[3]:.6g}" for name, s in numeric]
    return "\n".join(lines) + "\n"


def _extract_embedded_images(path: Path, out_dir: Path) -> list[Path]:
    prefix = EMBEDDED_MEDIA.get(path.suffix.lower())
    if not prefix:
        return []
    saved = []
    try:
        with zipfile.ZipFile(path) as z:
            for info in z.infolist():
                name, suffix = info.filename, Path(info.filename).suffix.lower()
                if not name.startswith(prefix) or suffix not in IMAGES or suffix in UNVIEWABLE_IMAGES:
                    continue
                if info.file_size <= MAX_PICTURE_BYTES:
                    target = out_dir / Path(name).name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(z.read(info))
                    saved.append(target)
    except zipfile.BadZipFile:
        return []
    return saved


def _convert(src: Path, rel: str, course: Path, sha: str) -> SourceFile:
    sources = course / "sources"
    suffix = src.suffix.lower()
    record = SourceFile(path=rel, kind="skipped", sha256=sha, bytes=src.stat().st_size)
    images_dir = sources / "images" / rel.rsplit(".", 1)[0]
    if suffix not in IMAGES and images_dir.is_dir():
        shutil.rmtree(images_dir, ignore_errors=True)  # pictures of an earlier conversion of this file
    pictures: list[Path] = []
    try:
        if suffix in IMAGES:
            target = sources / "images" / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)
            record.kind, record.images = "image", [target.relative_to(course).as_posix()]
            return record
        if suffix in MEDIA:
            record.note = "video/audio, not converted (describe it in brief.md if the course should use it)"
            return record
        if suffix in NOTEBOOKS:
            text, pictures = _notebook(src, images_dir, course)
            record.kind = "notebook"
            headings = _md_headings(text)
        elif suffix in TABLES:
            text = _table_summary(src, rel, TABLES[suffix])
            record.kind, headings = "table", []
        elif suffix in MARKITDOWN or suffix in OFFICE_COM:
            via_office = suffix in OFFICE_COM and (suffix not in MARKITDOWN or _is_ole(src))
            if not via_office:
                try:
                    text = _convert_markitdown(src)
                    pictures = _extract_embedded_images(src, images_dir)
                except Exception:  # noqa: BLE001 - corrupt or unusual files: let Office try
                    if suffix not in OFFICE_COM:
                        raise
                    via_office = True
            if via_office:
                slides = images_dir if suffix.startswith(".pp") else None
                text = _convert_office(src, slides, course)
                pictures = sorted(slides.glob("slide*.png")) if slides and slides.exists() else []
                record.note = "read through Microsoft Office (protected or legacy file)"
            record.kind = "converted"
            headings = _md_headings(text)
        elif suffix in TEXT:
            text = _read_text(src)
            record.kind = "text"
            headings = _latex_headings(text) if suffix in {".tex", ".sty"} else _md_headings(text)
        elif suffix in CODE:
            body = _read_text(src)
            text = f"# {rel}\n\n```{CODE[suffix]}\n{body}\n```\n"
            record.kind = "code"
            headings = [f"{len(body.splitlines())} lines of {CODE[suffix]}"]
        else:
            record.note = "unsupported file type (not converted)"
            return record
    except Exception as exc:  # noqa: BLE001 - one bad file must not stop the ingestion
        message = re.sub(r"\s+", " ", f"{type(exc).__name__}: {exc}")
        record.kind, record.note = "failed", message[:300]
        return record
    md_path = sources / "md" / f"{rel}.md"
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text(text, encoding="utf-8")
    record.markdown = md_path.relative_to(course).as_posix()
    record.images = [p.relative_to(course).as_posix() for p in pictures]
    record.headings = headings[:MAX_HEADINGS]
    record.title = headings[0] if headings else Path(rel).stem
    record.chars = len(text)
    return record


# --------------------------------------------------------------------------- walking the material


def _copy_first(name: str) -> tuple[int, int, str]:
    """Sort key: loose files first, then archives (often bundles of the same files); copies such as
    'x - Copy.pptx', 'x (1).pptx' or 'copie de x' after their original."""
    lowered = name.lower()
    is_copy = bool(re.search(r"(\bcop(y|ie)\b|\(\d+\)\.[^.]+$)", lowered))
    return (1 if Path(lowered).suffix in ARCHIVES else 0, 1 if is_copy else 0, lowered)


def _iter_materials(materials: Path) -> list[tuple[Path, str]]:
    if materials.is_file():
        return [(materials, materials.name)]
    files = []
    for path in materials.rglob("*"):
        rel = path.relative_to(materials)
        if not path.is_file() or path.name.lower() in IGNORED_NAMES or path.name.startswith("~$"):
            continue
        if any(part.startswith(".") or part in IGNORED_DIRS for part in rel.parts):
            continue
        files.append((path, rel.as_posix()))
    return sorted(files, key=lambda item: _copy_first(item[1]))


def _unpack(archive: Path, target: Path, sha: str) -> list[tuple[Path, str]]:
    """Unpack a ZIP archive into ``target`` (again only when its content changed) and list its files."""
    marker = target / ".unpacked"
    if target.is_file():  # a raw copy of the archive itself from an older converter
        target.unlink()
    if not (marker.exists() and marker.read_text(encoding="utf-8") == sha):
        shutil.rmtree(target, ignore_errors=True)
        with zipfile.ZipFile(archive) as z:
            if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED_BYTES:
                raise RuntimeError("archive larger than 500 MB when unpacked")
            for info in z.infolist():
                member = Path(info.filename)
                if info.is_dir() or member.is_absolute() or ".." in member.parts:
                    continue
                out = target / member
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(z.read(info))
        target.mkdir(parents=True, exist_ok=True)
        marker.write_text(sha, encoding="utf-8")
    return [(p, rel) for p, rel in _iter_materials(target) if p.name != ".unpacked"]


def find_brief(materials: Path) -> Path | None:
    """An optional author brief (title, audience, goals, length, wishes) in the materials folder."""
    if materials.is_file():
        return None
    by_name = {p.name.lower(): p for p in materials.iterdir() if p.is_file()}
    return next((by_name[n] for n in BRIEF_NAMES if n in by_name), None)


def write_digest(records: list[SourceFile], path: Path, brief: str | None) -> None:
    lines = [
        "# Source material digest",
        "",
        "Every file the author provided, converted for reading. Read the Markdown files under",
        "`sources/md/` and look at `sources/images/` when a figure matters (slide pictures, notebook",
        "figures, embedded images). For large files, read the sections you need. The original of",
        "`sources/md/<path>.md` is `sources/raw/<path>` (not in Git): reuse data files, code and",
        "notebooks from there when an activity needs them.",
        "",
    ]
    if brief:
        lines += [f"Author brief: `{brief}` (read it first; it overrides inferences).", ""]
    total = sum(r.chars for r in records)
    lines += [f"{len(records)} files · {total:,} characters of text", ""]
    for r in records:
        if r.kind in {"skipped", "failed", "duplicate", "archive"}:
            lines.append(f"- `{r.path}` — {r.kind}: {r.note}")
        elif r.kind == "image":
            lines.append(f"- `{r.path}` — image `{r.images[0]}`")
        else:
            extra = f", {len(r.images)} pictures in `sources/images/`" if r.images else ""
            note = f"; {r.note}" if r.note else ""
            lines.append(f"- `{r.markdown}` ← `{r.path}` ({r.kind}, {r.chars:,} chars{extra}{note})")
            lines += [f"  - {h[:120]}" for h in r.headings]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def ingest(materials: Path, course: Path, log=print) -> list[SourceFile]:
    """Copy and convert the materials into ``course/sources``; incremental by content and converter."""
    materials, course = materials.resolve(), course.resolve()
    if not materials.exists():
        raise FileNotFoundError(f"materials not found: {materials}")
    sources = course / "sources"
    index_path = sources / "index.json"
    previous = {}
    if index_path.exists():
        previous = {r["path"]: r for r in json.loads(index_path.read_text(encoding="utf-8")).get("files", [])}
    records: list[SourceFile] = []
    seen: dict[str, str] = {}  # sha256 -> first path with that content

    def add(src: Path, rel: str) -> None:
        sha = _sha256(src)
        if sha in seen:
            records.append(SourceFile(rel, "duplicate", sha, src.stat().st_size, note=f"same content as `{seen[sha]}`"))
            return
        seen[sha] = rel
        raw = sources / "raw" / rel
        if src.suffix.lower() in ARCHIVES:
            try:
                members = _unpack(src, raw, sha)
            except (zipfile.BadZipFile, RuntimeError, OSError) as exc:
                records.append(SourceFile(rel, "failed", sha, src.stat().st_size, note=str(exc)[:300]))
                log(f"  failed    {rel}  ({exc})")
                return
            records.append(SourceFile(rel, "archive", sha, src.stat().st_size, note=f"{len(members)} files unpacked"))
            for member, member_rel in members:
                add(member, f"{rel}/{member_rel}")
            return
        old = previous.get(rel)
        reusable = (
            old
            and old["sha256"] == sha
            and old.get("converter") == CONVERTER_VERSION
            and old["kind"] not in {"failed", "duplicate"}
            and (not old["markdown"] or (course / old["markdown"]).exists())
        )
        if reusable:
            records.append(SourceFile(**old))
            return
        if src != raw:
            raw.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, raw)
        record = _convert(raw, rel, course, sha)
        log(f"  {record.kind:<9} {rel}" + (f"  ({record.note})" if record.note else ""))
        records.append(record)

    for src, rel in _iter_materials(materials):
        add(src, rel)
    brief = find_brief(materials)
    brief_md = f"sources/md/{brief.relative_to(materials).as_posix()}.md" if brief else None
    index = {"materials": str(materials), "brief": brief_md, "files": [asdict(r) for r in records]}
    sources.mkdir(parents=True, exist_ok=True)
    index_path.write_text(json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8")
    write_digest(records, sources / "digest.md", brief_md)
    return records
