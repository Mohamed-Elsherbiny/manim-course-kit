import json
import shutil
from dataclasses import replace

import pytest

from course_kit.editions import compare
from course_kit.handouts import export, pages
from course_kit.registry import cache_clear, load_part


def test_materials(course_root, tmp_path):
    from PIL import Image
    from pptx import Presentation

    ch = load_part("demo").chapter("D01")
    ch = replace(
        ch,
        equations=("x^2",),
        narration=(replace(ch.narration[0], text="hello " * 500),),
        reflection=dict(question="why?", options=["a", "b"], correct=0, explanation="SECRET"),
    )
    figure = tmp_path / "figure.png"
    Image.new("RGB", (30, 20), "red").save(figure)
    out = tmp_path / "public"
    export(course_root, ch, out, figure=figure)
    assert (out / "notes.pdf").read_bytes().startswith(b"%PDF")
    deck = Presentation(out / "slides.pptx")
    assert len(deck.slides) == len(list(pages(ch, figure))) > 3
    assert "x^2" in deck.slides[-2].notes_slide.notes_text_frame.text
    assert "SECRET" not in (out / "exercises.md").read_text(encoding="utf-8")
    assert "SECRET" not in (out / "exercises.ipynb").read_text(encoding="utf-8")
    with pytest.raises(ValueError):
        export(course_root, ch, course_root / "public", True)
    export(course_root, ch, tmp_path / "private", True)
    assert "SECRET" in (tmp_path / "private" / "solutions.md").read_text(encoding="utf-8")


def test_pair(course_root, tmp_path):
    fr = shutil.copytree(course_root, tmp_path / "fr")
    path = fr / "content/course.json"
    path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), "language": "fr"}))
    for file in (fr / "content/demo/narration").glob("*.json"):
        data = json.loads(file.read_text(encoding="utf-8"))
        for s in data["segments"]:
            s["text"] = "mesure"
        file.write_text(json.dumps(data))
    initial = compare(course_root, fr, {}, False)
    path = course_root / "content/demo/narration/D01.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["segments"][0]["text"] = "Measurement"
    path.write_text(json.dumps(data))
    cache_clear()
    assert initial != compare(course_root, fr, {}, False)
    with pytest.raises(ValueError, match="term"):
        compare(course_root, fr, {"measurement": "capteur"}, False)


def test_media_probe(tmp_path):
    import io

    from course_kit.distribution import verify

    path = tmp_path / "video"
    path.write_bytes(b"012345")

    def fetch(req, timeout):
        if isinstance(req, str):
            return io.BytesIO(payload)
        assert req.get_header("Range") == "bytes=0-1"
        result = io.BytesIO(b"01")
        result.status = status
        result.headers = {"Content-Range": "bytes 0-1/6"}
        return result

    payload = b"012345"
    status = 206
    verify(path, "https://media.example/video", fetch)
    payload = b"01234x"
    with pytest.raises(ValueError, match="hash"):
        verify(path, "https://media.example/video", fetch)
    status = 200
    with pytest.raises(ValueError, match="Range"):
        verify(path, "https://media.example/video", fetch)


def test_storage_profiles(course_root):
    from course_kit.distribution import media_urls, verify

    ch = load_part("demo").chapter("D01")
    for profile, base in [
        (
            dict(provider="github", owner="org", repository="lessons", tag="v1.0"),
            "https://github.com/org/lessons/releases/download/v1.0",
        ),
        (
            dict(provider="supabase", project="example", bucket="videos"),
            "https://example.supabase.co/storage/v1/object/public/videos",
        ),
        (dict(provider="s3", base="https://objects.example/", bucket="videos"), "https://objects.example/videos"),
        (dict(provider="external", base="https://cdn.example/files"), "https://cdn.example/files"),
    ]:
        assert media_urls(profile, ch) == (base + "/demo-D01.mp4", base + "/demo-D01.vtt")
    for url in ["https://host/path?token=password", "http://host", "https://user:pw@host"]:
        with pytest.raises(ValueError):
            media_urls(dict(provider="external", base=url), ch)
        with pytest.raises(ValueError):
            verify(ch.video_path, url)
