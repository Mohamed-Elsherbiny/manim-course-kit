"""Generate the test ZIP outside the Moodle source and course trees."""

import json
import shutil
import sys
import tempfile
from pathlib import Path

from check_teaching import render

from course_kit.distribution import bundle
from course_kit.registry import load_part

with tempfile.TemporaryDirectory() as folder:
    root = shutil.copytree(Path(__file__).resolve().parents[1] / "tests/fixture_course", Path(folder) / "course")
    path = root / "content/demo/narration/D01.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["segments"] = data["segments"][:1]
    path.write_text(json.dumps(data), encoding="utf-8")
    chapter = load_part("demo", root).chapter("D01")
    render(chapter, "0.69", False)
    bundle(chapter, Path(sys.argv[1]))
