import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from PIL import Image

from course_kit import art_library, visuals


class DesignReuse(TestCase):
    def test_revision_and_attribution(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            library = root / "library"
            source = root / "test.png"
            for revision, color in enumerate(("blue", "green")):
                Image.new("RGB", (10, 10), color).save(source)
                path = visuals.import_canva(root, "car", source, "abc", 2, "CC BY", revision=str(revision))
                entry = art_library.import_cached_design(root, library, "car", "Author")
                layer = art_library.install(root / str(revision), entry)
                copied = root / str(revision) / "assets/visuals/local" / (layer["asset"] + ".json")
                record = json.loads(copied.read_text(encoding="utf-8"))
                assert record["rights"] == "CC BY"
                assert record["source"] == f"Author · Canva abc · page 2 · revision {revision}"
                assert record["sha256"] == json.loads(path.read_text(encoding="utf-8"))["sha256"]
            assert len(list(art_library.search(library, "AUTHOR"))) == 2
            visuals.cached_canva(root, "car", lambda _: None).write_bytes(b"damaged")
            with self.assertRaises(ValueError):
                art_library.import_cached_design(root, library, "car", "Author")
