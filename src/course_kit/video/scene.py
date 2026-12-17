"""Narrated Manim scenes and shared drawing helpers (Manim Community Edition).

Each ``with self.cue("c01"):`` block lasts at least as long as the cue's speech: the measured
duration of ``assets/audio/<part>/<chapter>_c01.wav`` when it exists (an instructor recording or
Kokoro audio from ``course-kit narrate generate``), otherwise a reading-time estimate for the
captioned silent edition. Synthesized audio whose text or speech settings no longer match the
script is rejected. Actual cue start/end times are written to ``build/timings/<quality>/`` and
used by the packager to build chapter-local WebVTT captions and the teacher slides.

Course scene modules subclass :class:`NarratedScene`, set ``part_id`` and ``chapter_id`` and
read all data from the course's shared numerical core, so videos and app show the same numbers.
"""

from __future__ import annotations

import inspect
import json
import sys
import time
from contextlib import ExitStack, contextmanager

import numpy as np
from manim import DOWN, LEFT, RIGHT, UP, Axes, Dot, MathTex, Scene, Text, VGroup, VMobject, config

from course_kit.narration.tts import cue_audio_info
from course_kit.registry import CUE_PAD, WORDS_PER_SECOND, load_part, project_root
from course_kit.storyboard import load_storyboard, placement
from course_kit.video.inputs import render_inputs

# Dark slide palette plus the Okabe-Ito colour-blind-safe accents. Courses map meanings onto
# the accents (for example INPUT = SKY_BLUE) and never rely on colour alone.
BG = "#101722"
FG = "#E8EDF3"
MUTED = "#8A97A8"
PANEL = "#1B2636"
SKY_BLUE = "#56B4E9"
ORANGE = "#E69F00"
BLUISH_GREEN = "#009E73"
REDDISH_PURPLE = "#CC79A7"
YELLOW = "#F0E442"
VERMILLION = "#D55E00"
BLUE = "#0072B2"

FONT = "Arial"
CAPTION_SAFE_Y = -2.9  # keep content above this line; captions are drawn below by the player

config.background_color = BG


def prose(text: str, size: float = 30, color: str = FG, **kw) -> Text:
    return Text(text, font=FONT, font_size=size, color=color, **kw)


def named_tex(*parts: tuple[str, str], size: float = 44, color: str = FG) -> tuple[MathTex, dict]:
    """Build a MathTex from (name, tex) pairs and return named sub-mobjects.

    This avoids fragile token indices: ``parts["damping"]`` always refers to the
    damping term regardless of how LaTeX tokenizes the expression.
    """
    tex = MathTex(*[p[1] for p in parts], font_size=size, color=color)
    return tex, {name: tex[i] for i, (name, _) in enumerate(parts)}


def staircase(t: np.ndarray, u: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Post-step (zero-order-hold) polyline of a piecewise-constant signal."""
    change = np.flatnonzero(np.diff(u) != 0) + 1
    xs, ys = [t[0]], [u[0]]
    for k in change:
        xs += [t[k], t[k]]
        ys += [u[k - 1], u[k]]
    xs.append(t[-1])
    ys.append(u[-1])
    return np.array(xs), np.array(ys)


def curve(axes: Axes, t: np.ndarray, y: np.ndarray, color: str, width: float = 4, max_points: int = 400) -> VMobject:
    step = max(1, int(np.ceil(t.size / max_points)))
    idx = np.r_[np.arange(0, t.size, step), t.size - 1]
    pts = [axes.c2p(float(a), float(b)) for a, b in zip(t[idx], y[idx], strict=True)]
    m = VMobject(stroke_color=color, stroke_width=width)
    m.set_points_as_corners(pts)
    return m


def step_curve(axes: Axes, t: np.ndarray, u: np.ndarray, color: str, width: float = 4) -> VMobject:
    """Piecewise-constant signal drawn with post-step corners (held until the next sample)."""
    xs, ys = staircase(t, u)
    m = VMobject(stroke_color=color, stroke_width=width)
    m.set_points_as_corners([axes.c2p(float(a), float(b)) for a, b in zip(xs, ys, strict=True)])
    return m


def markers(
    axes: Axes, t: np.ndarray, y: np.ndarray, n: int = 70, radius: float = 0.035, color: str = ORANGE
) -> VGroup:
    idx = np.linspace(0, t.size - 1, n).round().astype(int)
    group = VGroup(*[Dot(axes.c2p(float(t[i]), float(y[i])), radius=radius, color=color) for i in idx])
    return group.set_z_index(3)


def axes_box(
    x_range,
    y_range,
    width: float,
    height: float,
    x_label: str = "t [s]",
    y_label: str = "",
    label_size: float = 22,
) -> VGroup:
    ax = Axes(
        x_range=x_range,
        y_range=y_range,
        x_length=width,
        y_length=height,
        tips=False,
        axis_config={"color": MUTED, "stroke_width": 2, "include_numbers": True, "font_size": 20},
    )
    xl = prose(x_label, label_size, MUTED).next_to(ax.x_axis, DOWN, buff=0.3).align_to(ax, RIGHT)
    yl = prose(y_label, label_size, MUTED).next_to(ax, UP, buff=0.1).align_to(ax, LEFT)
    return VGroup(ax, xl, yl)


def legend(*items: tuple[str, str, str], size: float = 20) -> VGroup:
    """Legend entries (label, color, kind) where kind is line | dash | dots | step."""
    from manim import DashedLine, Line

    rows = VGroup()
    for label, color, kind in items:
        if kind == "dots":
            sym = VGroup(*[Dot(radius=0.04, color=color) for _ in range(3)]).arrange(RIGHT, buff=0.08)
        elif kind == "dash":
            sym = DashedLine(LEFT * 0.25, RIGHT * 0.25, color=color, dash_length=0.08)
        else:
            sym = Line(LEFT * 0.25, RIGHT * 0.25, color=color, stroke_width=4)
        rows.add(VGroup(sym, prose(label, size, FG)).arrange(RIGHT, buff=0.15))
    return rows.arrange(DOWN, aligned_edge=LEFT, buff=0.12)


class NarratedScene(Scene):
    """A scene whose beats are tied to narration cues (see the module docstring)."""

    chapter_id = "S00"
    part_id = "part01"

    def setup(self) -> None:
        self._scene_start = time.perf_counter()
        self.camera.background_color = BG
        part = load_part(self.part_id)
        self.chapter = part.chapter(self.chapter_id)
        self.cues = {c.cue: c for c in self.chapter.narration}
        self.timings: list[dict] = []
        self.used_audio = False
        self.audio_sources: set[str] = set()
        self.used_experiments: dict[str, str] = {}
        self.recorded_inputs: list[str] = []
        self.storyboard = load_storyboard(project_root(), self.chapter, self.record_input)
        self.story_art = {}
        if self.storyboard:
            self.camera.background_color = self.storyboard.style["palette"]["background"]

    def _enter_art(self, cue_id, stack):
        from manim import FadeIn, ImageMobject, SVGMobject

        from course_kit.video.clip import clip_image

        fades = []
        minimum = 0.0
        for layer in self.storyboard.cues[cue_id]["layers"]:
            source = self.storyboard.assets[cue_id, layer["id"]]
            if source is None:
                continue
            width, height, center = placement(
                self.storyboard.style, layer, self.camera.frame_width, self.camera.frame_height
            )
            if source.suffix == ".svg":
                image = SVGMobject(str(source), use_svg_cache=False)
                image.scale(min(width / image.width, height / image.height))
            elif source.suffix == ".mp4":
                minimum = max(minimum, layer["duration"])
                image = stack.enter_context(clip_image(source, layer["duration"]))
                image.scale_to_fit_width(width)
            else:
                image = ImageMobject(str(source)).scale_to_fit_width(width)
            image.move_to(center)
            self.story_art[layer["id"]] = image
            self.add(image)
            if layer["motion"] == "fade":
                fades.append(FadeIn(image))
        if fades:
            self.play(*fades, run_time=0.4)
        return minimum

    def record_input(self, path) -> None:
        """Record a data file the scene reads (for example a generated dataset): editing it makes the
        chapter's video stale. Python modules under the course root are recorded automatically."""
        self.recorded_inputs.append(str(path))

    def record_experiment(self, key: str, fingerprint: str) -> None:
        """Record which dataset the scene shows, so tests can check the app offers the same one."""
        self.used_experiments[key] = fingerprint

    def update_mobjects(self, dt):
        super().update_mobjects(dt)
        if getattr(self, "_measuring", False) and self.now() >= self._next_measurement:
            self._measure()
            self._next_measurement = self.now() + 0.35

    def _measure(self):
        from manim import ManimColor

        from course_kit.quality import capture

        captions = [0, 0.862, 1, 1]
        if self.storyboard:
            w, h = self.storyboard.style["canvas"]
            x, y, cw, ch = self.storyboard.style["captions"]
            captions = [x / w, y / h, (x + cw) / w, (y + ch) / h]
        self._layout.append(
            dict(
                time=round(self.now(), 3),
                objects=capture(self),
                background=ManimColor(self.camera.background_color).to_hex(),
                captions=captions,
            )
        )

    def now(self) -> float:
        return float(self.renderer.time)

    @contextmanager
    def cue(self, cue_id: str, min_tail: float = 0.3):
        c = self.cues[cue_id]
        start = self.now()
        info = cue_audio_info(self.chapter, cue_id)
        if info["status"] == "stale":
            raise RuntimeError(
                f"{info['path'].name} was synthesized from other text or speech settings; run "
                f"course-kit narrate generate --part {self.part_id} --chapter {self.chapter_id}"
            )
        has_audio = info["status"] != "missing"
        if has_audio:
            self.add_sound(str(info["path"]))
            target = info["duration_s"] + 0.25
            self.used_audio = True
            self.audio_sources.add(info["source"])
        else:
            target = c.words / WORDS_PER_SECOND + CUE_PAD
        self._layout = []
        self._next_measurement = start
        self._measuring = True
        with ExitStack() as stack:
            if self.storyboard:
                target = max(target, self._enter_art(cue_id, stack))
            yield
            remaining = target - (self.now() - start)
            self.wait(max(remaining, min_tail))
            self._measure()
            self._measuring = False
            if self.story_art:
                self.remove(*self.story_art.values())
                self.story_art.clear()
        self.timings.append(
            {
                "cue": cue_id,
                "layout": self._layout,
                "beat": c.beat,
                "start": start,
                "end": self.now(),
                "text": c.text,
                "audio": has_audio,
                "audio_source": info["source"],
                "audio_duration_s": round(info["duration_s"], 3) if has_audio else None,
            }
        )

    def tear_down(self) -> None:
        out = project_root() / "build" / "timings" / f"{config.pixel_height}p{int(config.frame_rate)}"
        out.mkdir(parents=True, exist_ok=True)
        payload = {
            "chapter_id": self.chapter_id,
            "part_id": self.part_id,
            "scene_class": type(self).__name__,
            "duration": self.now(),
            "scene_seconds": round(time.perf_counter() - self._scene_start, 3),
            "narrated": self.used_audio,
            "audio_sources": sorted(self.audio_sources),
            "pixel_width": config.pixel_width,
            "pixel_height": config.pixel_height,
            "frame_rate": config.frame_rate,
            "experiments": dict(self.used_experiments),
            "cues": self.timings,
            "inputs": render_inputs(project_root(), self._module_files(), self.recorded_inputs),
        }
        (out / f"{self.chapter_id}.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def _module_files(self) -> list[str]:
        files = [inspect.getfile(type(self))]
        files += [getattr(m, "__file__", None) or "" for m in list(sys.modules.values())]
        return files

    def chapter_title(self, subtitle: str | None = None) -> VGroup:
        t = prose(f"{self.chapter_id} · {self.chapter.title}", 26, MUTED)
        t.to_corner(UP + LEFT, buff=0.35)
        return VGroup(t)
