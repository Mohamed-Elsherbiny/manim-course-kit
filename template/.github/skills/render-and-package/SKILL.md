---
name: render-and-package
description: "Produce the app-ready media for course chapters: data generation, narration audio, draft and final Manim renders, MP4/WebVTT packaging, frame inspection and media tests. Use when asked to render, re-render, package, publish or fix chapter videos, captions or audio sync."
---

# Render and package chapter media

Run from the course root. Check the machine first with `uv run course-kit check` (LaTeX with
`latex` and `dvisvgm`, libx264, aac; Kokoro assets for narration).

## Order

1. `uv run python scripts/generate_<part>_data.py` (datasets, fits, readable scripts).
2. Narration: `uv run course-kit narrate status --part <part>`; if anything is stale or missing,
   `uv run --group narration course-kit narrate generate --part <part> --all`.
3. Draft: `uv run course-kit render --part <part> --chapter <id>` (854x480@15, packaged).
4. Inspect: `uv run course-kit frames assets/video/<part>/<id>.mp4 <t1> <t2> ...` and look at the
   PNGs in `build/frames/`; fix the scene (skill `author-manim-scene`) and repeat.
5. Final: `uv run course-kit render --part <part> --all --quality final` (1920x1080@30).
6. Verify: `uv run course-kit probe assets/video/<part>/<id>.mp4` (h264, yuv420p, aac when
   narrated, faststart) and `uv run pytest tests/test_content_media.py`.

## What packaging guarantees

`course-kit render` packages automatically (`--no-package` to skip; `course-kit package` to redo):
H.264/yuv420p MP4 with AAC and `+faststart` at `assets/video/<part>/<id>.mp4`, chapter-local
WebVTT captions from the measured cue timings at `assets/captions/<part>/<id>.vtt`, and
`<id>_timing.json` (used by the app for durations and by the teacher slides). Each chapter
reports `status: ok` or the failed check.

## Notes

- A render fails if a cue's audio is stale; regenerate narration first, never bypass the check.
- Videos are not committed (`assets/video/` is ignored); audio, captions and timings are.
- The app never renders; without a video it shows the transcript and the activity.
- Failures print the last Manim output; LaTeX errors usually mean a missing MiKTeX/TeX Live package.
