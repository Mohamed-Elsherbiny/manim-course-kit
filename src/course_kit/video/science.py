"""Manim drawing primitives. Import course_kit.science alone in the learner app."""

import numpy as np
from manim import Arrow, DashedVMobject, Dot, Line, RoundedRectangle, Text, VGroup, VMobject

from course_kit import science


def path(axes, xy, color, width=3, dashed=False):
    points = science.projected(axes, xy)
    if np.all(points == points[0]):
        return Dot(points[0], color=color)
    line = VMobject(stroke_color=color, stroke_width=width).set_points_as_corners(points)
    return DashedVMobject(line, num_dashes=40) if dashed else line


def density(axes, mean, sigma, color, x_range, dashed=False):
    low, high = x_range
    if low >= high:
        raise ValueError("Expected increasing density bounds.")
    x = np.linspace(low, high, 241)
    return path(axes, np.column_stack((x, science.gaussian(x, mean, sigma))), color, 4, dashed)


def ellipse(axes, mean, covariance, color, n_sigma=2.0, dashed=False):
    return path(axes, science.covariance_ellipse(mean, covariance, n_sigma), color, 4, dashed)


def band(axes, x, lower, upper, color, opacity=0.3):
    points = science.projected(axes, science.uncertainty_band(x, lower, upper))
    return VMobject(stroke_width=0).set_points_as_corners(points).set_fill(color, opacity)


def sensor(axes, origin, distance, bearing_rad, color):
    return path(axes, science.sensor_ray(origin, distance, bearing_rad), color)


def matrix(values, *, decimals=2, font_size=26, units=""):
    """Decimal matrix with aligned columns and optional shared unit, without LaTeX."""
    values = np.asarray(values, dtype=float)
    if values.ndim != 2 or not values.size or not np.all(np.isfinite(values)):
        raise ValueError("Expected a nonempty finite matrix.")
    rows, cols = values.shape
    cells = VGroup(*(Text(f"{v:.{decimals}f}", font_size=font_size) for v in values.flat))
    cells.arrange_in_grid(rows=rows, cols=cols, buff=0.22)
    result = VGroup(cells)
    for sign in (-1, 1):
        x = sign * (cells.width / 2 + 0.16)
        y = cells.height / 2 + 0.1
        result.add(Line([x, -y, 0], [x, y, 0]))
        for yy in (-y, y):
            result.add(Line([x, yy, 0], [x - sign * 0.1, yy, 0]))
    if units:
        result.add(Text(units, font_size=font_size).next_to(result))
    return result


def block_chain(labels, *, color="#56B4E9", font_size=26):
    """Left-to-right signal flow with each label, box and arrow separately accessible."""
    if not labels or any(not isinstance(s, str) or not s.strip() for s in labels):
        raise ValueError("Supply nonempty block labels.")
    blocks = VGroup()
    for label in labels:
        text = Text(label, font_size=font_size)
        blocks.add(
            VGroup(
                RoundedRectangle(width=text.width + 0.5, height=text.height + 0.45, corner_radius=0.1, color=color),
                text,
            )
        )
    blocks.arrange(buff=0.85)
    arrows = VGroup(
        *(Arrow(a.get_right(), b.get_left(), buff=0.07, color=color) for a, b in zip(blocks, blocks[1:], strict=False))
    )
    return VGroup(blocks, arrows)
