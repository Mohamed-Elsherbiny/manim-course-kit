"""Run after check_wheel.py with Copier and Plotly installed in the same environment."""

import os
import sys
import tempfile
from pathlib import Path

os.environ["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"


def check():
    from streamlit.testing.v1 import AppTest

    from course_kit.deploy_cli import profile
    from course_kit.factory.commands import scaffold, template_source
    from course_kit.registry import course_context, load_part

    assert template_source().resolve().is_relative_to(Path(sys.prefix).resolve())
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)
        manifest = folder / "catalog.toml"
        entries = []
        for name in ("estimation", "control"):
            root = folder / name
            scaffold(root, name, "en")
            sys.path.insert(0, str(root / "src"))
            with course_context(root):
                assert load_part("part01").chapter("S01")
                assert not profile(root, "init")
                assert profile(root, "check"), "A fresh course without media must not pass deployment checks"
            entries.append(f'[[courses]]\nroot="{name}"\nlabs="{name}.ui.labs"\naccess="guest"\n')
        manifest.write_text("\n".join(entries), encoding="utf-8")
        app = AppTest.from_string(f"from course_kit.ui.catalog import run_manifest\nrun_manifest({str(manifest)!r})")
        app.run(timeout=20)
        assert not app.exception
        for name in ("estimation", "control"):
            app.button(key=f"catalog_open_{name}").click().run(timeout=20)
            assert not app.exception
            app.radio[1].set_value("S01").run(timeout=20)
            assert not app.exception
            app.button(key="catalog_home").click().run(timeout=20)
            assert not app.exception
        print("Two generated courses opened and switched with identical chapter IDs")


if __name__ == "__main__":
    check()
