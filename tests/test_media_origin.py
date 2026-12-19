import io
import runpy
import tempfile
from pathlib import Path
from unittest import TestCase
from urllib.error import HTTPError

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/check_media_origin.py"
check_object = runpy.run_path(str(SCRIPT))["check_object"]


class Response(io.BytesIO):
    def read(self, size=-1):
        if not 0 < size <= 1024**2:
            raise AssertionError("Unbounded read")
        return super().read(size)


class MediaOrigin(TestCase):
    def test_digest_range_and_failures(self):
        data = bytes(range(251)) * 10000
        url = "https://example.org/course.mp4"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "course.mp4"
            path.write_bytes(data)

            def origin(request, timeout):
                if isinstance(request, str):
                    return Response(data)
                start, end = map(int, request.get_header("Range")[6:].split("-"))
                reply = Response(data[start : end + 1])
                reply.status = 206
                reply.headers = {"Content-Range": f"bytes {start}-{end}/{len(data)}"}
                return reply

            assert check_object(path, url, origin) == len(data)

            def broken_seek(request, timeout):
                reply = origin(request, timeout)
                if not isinstance(request, str) and request.get_header("Range") != "bytes=0-1":
                    reply.headers.clear()
                return reply

            self.assertRaises(ValueError, check_object, path, url, broken_seek)
            path.write_bytes(data[:-1] + b"x")
            self.assertRaises(ValueError, check_object, path, url, origin)

            def missing(request, timeout):
                raise HTTPError(url, 404, "missing", {}, None)

            self.assertRaises(HTTPError, check_object, path, url, missing)
