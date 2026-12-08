"""Shared engine for narrated Manim + Streamlit courses.

Modules that need only the standard library, NumPy and SciPy: :mod:`course_kit.registry`,
:mod:`course_kit.scripts_md`, :mod:`course_kit.narration.tts`. Optional stacks are imported
only by the modules that need them: Streamlit (:mod:`course_kit.ui`), Manim
(:mod:`course_kit.video.scene`), PyAV (:mod:`course_kit.video.package`) and Kokoro
(:mod:`course_kit.narration.kokoro_engine`).

``__version__`` is the installed package version; ``pyproject.toml`` is its only source.
"""

from importlib.metadata import PackageNotFoundError, version

__version__ = "0+unknown"  # a source tree on sys.path that was never installed
for _dist in ("manim-course-kit", "course-kit"):  # the PyPI name, then the pre-0.2 local name
    try:
        __version__ = version(_dist)
        break
    except PackageNotFoundError:
        pass
