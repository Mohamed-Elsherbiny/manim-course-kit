"""Loopback-only comparison prototype. All course files are temporary."""

import tempfile
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from course_kit.lesson_builder import create
from course_kit.static_site import export

HERE = Path(__file__).resolve().parent
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


@app.get("/")
def index():
    return FileResponse(HERE / "index.html")


@app.get("/editor.js")
def bundle():
    return FileResponse(HERE / "editor.js", media_type="application/javascript")


@app.post("/practice")
def build(draft: dict):
    try:
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            course = create(draft, folder)
            archive = folder / "practice.zip"
            export(course, archive, media="text")
            return Response(archive.read_bytes(), media_type="application/zip")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
