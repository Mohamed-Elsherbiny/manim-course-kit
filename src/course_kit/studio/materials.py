"""Local lecture material selection. Keep the index private to this Studio session."""

import hashlib
import heapq
import inspect
import os
import re
import tempfile
from pathlib import Path

import streamlit as st

MIB = 1024**2
TYPES = ("pdf", "docx", "pptx", "txt", "md")


def limits():
    with st.expander("Upload settings"):
        each = st.number_input("MB per file", min_value=1, value=500, key="lecture_each")
        total = st.number_input("MB combined", min_value=1, value=5120, key="lecture_total")
        st.caption("Browser uploads use memory. For large collections use a local folder in Course with Copilot.")
    return each, total


def uploader(label, each, **kwargs):
    if "max_upload_size" in inspect.signature(st.file_uploader).parameters:
        kwargs["max_upload_size"] = each
    return st.file_uploader(label, **kwargs)


def validate(files, each, total):
    for f in files:
        if not 0 < f.size <= each * MIB:
            raise ValueError(f"{f.name} must be nonempty and at most {each} MB.")
    if sum(f.size for f in files) > total * MIB:
        raise ValueError(f"These files exceed {total} MB combined. Adjust Upload settings or use a local folder.")


def scan(root):
    if not root.is_dir():
        raise ValueError("Choose an existing folder on this computer.")
    files = []
    for base, dirs, names in os.walk(root, onerror=raise_error):
        dirs[:] = [d for d in dirs if not d.startswith(".") and not (Path(base) / d).is_symlink()]
        for name in names:
            path = Path(base) / name
            if name.startswith((".", "~$")) or path.suffix.lower()[1:] not in TYPES:
                continue
            if not path.is_symlink() and path.is_file() and path.stat().st_size:
                files.append(path)
    if not files:
        raise ValueError("No nonempty PDF, Word, PowerPoint, Markdown or text files found.")
    return sorted(files)


def raise_error(error):
    raise error


def fingerprint(item):
    if isinstance(item, Path):
        with item.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").digest()
    if isinstance(item, bytes):
        return hashlib.sha256(item).digest()
    return hashlib.sha256(item.getbuffer()).digest()


def stage(item, target, expected):
    if isinstance(item, bytes):
        target.write_bytes(item)
        return
    if isinstance(item, Path):
        stream = item.open("rb")
    else:
        stream = item
        stream.seek(0)
    digest = hashlib.sha256()
    try:
        with target.open("xb") as out:
            while block := stream.read(MIB):
                digest.update(block)
                out.write(block)
    finally:
        if isinstance(item, Path):
            stream.close()
        else:
            stream.seek(0)
    if digest.digest() != expected:
        target.unlink()
        raise OSError("Material changed. Review the files again.")


def extract(path, output):
    if path.suffix.lower() in (".txt", ".md"):
        with path.open(encoding="utf-8-sig") as source:
            while chunk := source.read(65536):
                output.write(chunk)
    elif path.suffix.lower() == ".pdf":
        from pdfminer.high_level import extract_text_to_fp

        with path.open("rb") as source:
            from pdfminer.layout import LAParams

            extract_text_to_fp(source, output.file, codec=None, laparams=LAParams(), disable_caching=True)
    else:
        from markitdown import MarkItDown

        output.write(MarkItDown(enable_plugins=False).convert(str(path)).text_content)


def passages(files, root, cache, query):
    terms = set(re.findall(r"\w{3,}", query.casefold()))
    best = []
    skipped = []
    for path in files:
        name = str(path.relative_to(root))
        try:
            stat = path.stat()
            key = hashlib.sha256(
                repr((path, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_ino)).encode()
            ).hexdigest()
            index = cache / key
            if not index.exists():
                with tempfile.NamedTemporaryFile(mode="w", encoding="utf8", dir=cache, delete=False) as out:
                    try:
                        extract(path, out)
                    except Exception:
                        Path(out.name).unlink(missing_ok=True)
                        raise
                Path(out.name).replace(index)
            readable = False
            with index.open(encoding="utf8") as source:
                offset = 0
                while chunk := source.read(2600):
                    offset += 1
                    if not chunk.strip():
                        continue
                    readable = True
                    score = len(terms.intersection(re.findall(r"\w{3,}", chunk.casefold())))
                    entry = (score, -offset, name, chunk)
                    if len(best) < 8:
                        heapq.heappush(best, entry)
                    else:
                        heapq.heappushpop(best, entry)
            if not readable:
                skipped.append(name)
        except Exception:
            skipped.append(name)
    return "\n\n".join(f"[{name}, section {-n}]\n{text}" for _, n, name, text in sorted(best, reverse=True))[
        :24000
    ], skipped


def choose(draft):
    if st.radio("Material source", ["Upload files", "Local folder"], horizontal=True) == "Upload files":
        each, total = limits()
        files = uploader(
            f"Add lecture files ({each} MB each, {total} MB total)", each, type=list(TYPES), accept_multiple_files=True
        )
        validate(files, each, total)
        return [f.name for f in files], files
    folder = st.text_input("Local folder path", placeholder="~/Documents/Lectures")
    st.caption("Includes subfolders. Hidden files, symbolic links and empty files are skipped. No upload size limit.")
    if not folder.strip():
        raise ValueError("Enter a folder path or switch to Upload files.")
    root = Path(folder.strip()).expanduser().resolve()
    files = scan(root)
    names = [str(f.relative_to(root)) for f in files]
    st.caption(f"{len(files)} documents · {sum(f.stat().st_size for f in files) / MIB:,.1f} MB")
    with st.expander("Included documents"):
        st.text("\n".join(names))
    if st.checkbox("Include complete files instead of selected passages"):
        st.warning("All listed documents will be copied into the job after approval. Allow enough disk space.")
        return names, files
    st.caption("Rank passages by words shared with your title, goal and notes. Review the excerpts before approval.")
    query = " ".join(draft.values())
    if not query.strip():
        raise ValueError("Add a lesson title or goal to select passages.")
    if "lecture_cache" not in st.session_state:
        st.session_state.lecture_cache = tempfile.TemporaryDirectory()
    with st.spinner("Selecting relevant passages locally…"):
        text, skipped = passages(files, root, Path(st.session_state.lecture_cache.name), query)
    if skipped:
        st.warning("Could not extract text from " + ", ".join(skipped))
    if not text:
        raise ValueError("No readable passages. Try searchable documents or include complete files.")
    st.text(text)
    return ["Selected passages.txt"], [text.encode()]
