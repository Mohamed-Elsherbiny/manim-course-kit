import io
import json
from unittest.mock import Mock

import pytest
from PIL import Image
from test_storyboard import hybrid

from course_kit import canva_sync as sync
from course_kit import storyboard as sb
from course_kit.registry import load_part
from course_kit.visuals import cached_canva


def test_sync_and_replay(course_root, monkeypatch):
    image = io.BytesIO()
    Image.new("RGB", (596, 336), "navy").save(image, format="PNG")
    revision = 1
    requests = []

    def request(host, path, **kwargs):
        requests.append(path)
        if host == "export-download.canva.com":
            assert "token" not in kwargs
            return image.getvalue()
        assert kwargs["token"] == "private"
        if path.endswith("designs/DEMO"):
            return json.dumps({"design": {"updated_at": revision, "page_count": 1}})
        assert kwargs["body"]["format"] == {"type": "png", "pages": [1]}
        return json.dumps({"job": {"status": "success", "urls": ["https://export-download.canva.com/page?temporary"]}})

    monkeypatch.setenv("CANVA_ACCESS_TOKEN", "private")
    monkeypatch.setattr(sync, "_request", request)
    args = (course_root, "opener", "DEMO", 1, "sample")
    manifest = sync.sync(*args)
    assert sync.sync(*args) == manifest
    assert requests.count("/rest/v1/exports") == 1
    assert not any(word in manifest.read_text() for word in ("temporary", "private", "https://"))
    revision = 2
    sync.sync(*args)
    assert requests.count("/rest/v1/exports") == 2
    previous = manifest.read_bytes()
    revision = 3
    image = io.BytesIO(b"damaged")
    with pytest.raises(OSError):
        sync.sync(*args)
    assert manifest.read_bytes() == previous
    monkeypatch.delenv("CANVA_ACCESS_TOKEN")
    chapter = load_part("demo").chapter("D01")
    sb.write_text_atomic(course_root / sb.STYLE, json.dumps(sb.DEFAULT_STYLE))
    board = hybrid(chapter)
    sb.write_text_atomic(course_root / sb.board_path(chapter), json.dumps(board))
    recorded = []
    result = sb.load_storyboard(course_root, chapter, recorded.append)
    assert result.assets["c01", "title"] == cached_canva(course_root, "opener", lambda p: None)
    assert len(recorded) == 4
    board["cues"][0]["layers"][0]["size"] = [1920, 1080]
    sb.write_text_atomic(course_root / sb.board_path(chapter), json.dumps(board))
    with pytest.raises(ValueError, match="actual dimensions"):
        sb.load_storyboard(course_root, chapter)


def test_job_and_template(monkeypatch):
    monkeypatch.setattr(sync.time, "sleep", lambda s: None)
    api = Mock(
        side_effect=[
            {"dataset": {"title": {"type": "text"}}},
            {"job": {"id": "a", "status": "in_progress"}},
            {"job": {"status": "success", "result": {"design": {"id": "created"}}}},
        ]
    )
    monkeypatch.setattr(sync, "api", api)
    assert sync.autofill("test", {"title": "Test"}) == "created"
    assert api.call_args_list[1].args[1]["data"]["title"]["text"] == "Test"
    api = Mock(return_value={"job": {"status": "in_progress", "id": "a"}})
    monkeypatch.setattr(sync, "api", api)
    with pytest.raises(ValueError, match="timed out"):
        sync.job("exports", {})
    assert api.call_count == 31


def test_failure_limits(monkeypatch):
    monkeypatch.setattr(sync.time, "sleep", lambda s: None)
    factory = Mock()
    monkeypatch.setattr(sync, "HTTPSConnection", factory)
    response = factory.return_value.getresponse.return_value
    response.status = 503
    with pytest.raises(ValueError):
        sync._request("api.canva.com", "/test")
    assert factory.call_count == 3
    with pytest.raises(ValueError):
        sync._request("api.canva.com", "/test", body={})
    assert factory.call_count == 4
    response.status = 403
    with pytest.raises(ValueError, match="denied"):
        sync._request("api.canva.com", "/test")
