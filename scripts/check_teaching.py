"""Measure both reviewer protocols on a real, local OCR task. No cloud requests or model keys."""

import base64
import json
import os
import re
import shutil
import ssl
import subprocess
import tempfile
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import av
from PIL import Image, ImageDraw, ImageFont

from course_kit.factory.teaching import StepFailed, review
from course_kit.registry import load_part
from course_kit.video.package import build_vtt


def render(ch, value, bad):
    image = Image.new("RGB", (640, 360), "white")
    ImageDraw.Draw(image).text((90, 125), f"Gain {value}", font=ImageFont.truetype("DejaVuSans.ttf", 72), fill="black")
    ch.video_path.parent.mkdir(parents=True, exist_ok=True)
    ch.caption_path.parent.mkdir(parents=True, exist_ok=True)
    with av.open(str(ch.video_path), "w") as out:
        stream = out.add_stream("mpeg4", rate=10)
        stream.codec_context.width, stream.codec_context.height = 640, 360
        for _ in range(40):
            out.mux(stream.encode(av.VideoFrame.from_image(image)))
        out.mux(stream.encode())
    label = dict(box=[0.1, 0.3, 0.8, 0.6], size=72, color="#000000")
    sample = dict(time=2, objects=[label, label] if bad else [label], background="#ffffff", captions=[0, 0.86, 1, 1])
    cues = [dict(cue="c01", start=0, end=4, text=ch.narration[0].text, layout=[sample])]
    timing = dict(
        chapter_id=ch.id,
        part_id=ch.part_id,
        scene_class=ch.scene_class,
        duration=4,
        narrated=False,
        audio_sources=[],
        pixel_width=640,
        pixel_height=360,
        cues=cues,
    )
    ch.timing_path.write_text(json.dumps(timing), encoding="utf-8")
    ch.caption_path.write_text(build_vtt(cues), encoding="utf-8")


class Reader(BaseHTTPRequestHandler):
    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path != "/v1/chat/completions" or request["model"] != "tesseract":
            self.send_error(404)
            return
        text, *frames = request["messages"][0]["content"]
        prompt = json.loads(text["text"].split("\n", 1)[1])
        values = []
        for frame in frames:
            png = base64.b64decode(frame["image_url"]["url"].split(",", 1)[1])
            result = subprocess.run(
                ["tesseract", "stdin", "stdout", "--psm", "7"], input=png, capture_output=True, check=True, timeout=10
            )
            values.append(re.search(r"\d+\.\d+", result.stdout.decode()).group())
        expected = re.search(r"\d+\.\d+", prompt["script"][0]).group()
        issues = [f["issue"] for f in prompt["findings"] if not f["exception"]]
        for value, sample in zip(values, prompt["frames"], strict=True):
            if value != expected:
                issues.append(f"{sample['seconds']}s: observed {value}, expected {expected}")
        reply = {
            "choices": [{"message": {"content": " | ".join(issues) or "consistent"}}],
            "usage": {"frames": len(values)},
        }
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(reply).encode())


@contextmanager
def endpoint(preset, tmp):
    scheme = "http"
    with HTTPServer(("127.0.0.1", 0), Reader) as server:
        if preset == "compatible":
            scheme = "https"
            cert, key = tmp / "cert.pem", tmp / "key.pem"
            subprocess.run(
                [
                    "openssl",
                    "req",
                    "-x509",
                    "-newkey",
                    "rsa:2048",
                    "-nodes",
                    "-days",
                    "1",
                    "-subj",
                    "/CN=localhost",
                    "-addext",
                    "subjectAltName=IP:127.0.0.1",
                    "-keyout",
                    str(key),
                    "-out",
                    str(cert),
                ],
                capture_output=True,
                check=True,
            )
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(cert, key)
            server.socket = ctx.wrap_socket(server.socket, server_side=True)
            os.environ["SSL_CERT_FILE"] = str(cert)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"{scheme}://127.0.0.1:{server.server_port}/v1/chat/completions"
        finally:
            server.shutdown()
            thread.join()


def check():
    os.environ.pop("COURSE_KIT_REVIEW_KEY", None)
    for preset in ("local", "compatible"):
        with tempfile.TemporaryDirectory() as folder:
            tmp = Path(folder)
            root = shutil.copytree(Path(__file__).resolve().parents[1] / "tests/fixture_course", tmp / "demo")
            path = root / "content/demo/narration/D01.json"
            path.write_text(
                json.dumps(
                    dict(chapter_id="D01", segments=[dict(cue="c01", beat="gain", text="The Kalman gain is 0.69.")])
                ),
                encoding="utf-8",
            )
            ch = load_part("demo", root).chapter("D01")
            with endpoint(preset, tmp) as url:
                logs = []
                for i, value in enumerate(("0.96", "0.69", "0.69")):
                    render(ch, value, i == 0)
                    try:
                        log = review(
                            root,
                            ch,
                            preset,
                            "tesseract" if i < 2 else "missing",
                            url,
                            rounds=3,
                            ceiling=int(preset == "compatible"),
                            budget=3,
                        )
                    except StepFailed:
                        assert i == 2
                        log = root / "build/quality/demo/D01/review-3.json"
                    logs.append(json.loads(log.read_text(encoding="utf-8")))
                assert "overlap" in logs[0]["advice"] and "observed 0.96, expected 0.69" in logs[0]["advice"]
                assert logs[1]["advice"] == "consistent" and logs[2]["status"] == "failed"
                assert set(logs[0]["frames"]).isdisjoint(logs[1]["frames"])
                assert all((log.parent / name).exists() for entry in logs for name in entry["frames"])
                print("OCR benchmark", preset, [(r["seconds"], r["usage"], r["status"]) for r in logs])


if __name__ == "__main__":
    check()
