"""Numerical geometry shared by lab plots and Manim. Coordinates stay in physical units."""

import hashlib
import json

import numpy as np


def _finite(values):
    array = np.asarray(values, dtype=float)
    if not np.all(np.isfinite(array)):
        raise ValueError("Expected finite values.")
    return array


def gaussian(x, mean, sigma):
    """Normal density in inverse x units, with sigma in the same units as x."""
    mean, sigma = _finite([mean, sigma])
    if sigma <= 0:
        raise ValueError("Standard deviation must be positive.")
    return np.exp(-0.5 * ((_finite(x) - mean) / sigma) ** 2) / (sigma * np.sqrt(2 * np.pi))


def covariance_ellipse(mean, covariance, n_sigma=2.0, samples=120):
    """Closed contour in data space. A singular covariance gives a line or point."""
    center, matrix = _finite(mean), _finite(covariance)
    if center.shape != (2,) or matrix.shape != (2, 2) or not np.isfinite(n_sigma) or n_sigma <= 0:
        raise ValueError("Expected a 2D mean, 2 by 2 covariance and positive sigma multiplier.")
    if type(samples) is not int or samples < 4:
        raise ValueError("Use at least four samples.")
    tolerance = 32 * np.finfo(float).eps * np.abs(matrix).max()
    if not np.allclose(matrix, matrix.T, rtol=0, atol=tolerance):
        raise ValueError("Covariance must be symmetric.")
    values, vectors = np.linalg.eigh(matrix)
    if values.min() < -tolerance:
        raise ValueError("Covariance must be positive semidefinite.")
    theta = np.linspace(0, 2 * np.pi, samples + 1)
    circle = np.column_stack((np.cos(theta), np.sin(theta)))
    points = center + n_sigma * (circle * np.sqrt(np.maximum(values, 0))) @ vectors.T
    points[-1] = points[0]
    return points


def uncertainty_band(x, lower, upper):
    """Polygon vertices following the upper edge then returning along the lower edge."""
    x, lo, hi = map(_finite, (x, lower, upper))
    if x.ndim != 1 or len(x) < 2 or x.shape != lo.shape or lo.shape != hi.shape:
        raise ValueError("Expected matching vectors of length at least two.")
    if np.any(np.diff(x) <= 0) or np.any(lo > hi):
        raise ValueError("Use increasing x and lower bounds no greater than upper bounds.")
    return np.vstack((np.column_stack((x, hi)), np.column_stack((x, lo))[::-1], [x[0], hi[0]]))


def sensor_ray(origin, distance, bearing_rad):
    """Cartesian origin and endpoint. Bearing is counterclockwise from positive x."""
    start = _finite(origin)
    distance, angle = _finite([distance, bearing_rad])
    if start.shape != (2,) or distance < 0:
        raise ValueError("Expected a 2D origin and nonnegative range.")
    return np.vstack((start, start + distance * np.array([np.cos(angle), np.sin(angle)])))


def projected(axes, xy):
    """Convert each data point using the actual axes, including unequal scale factors."""
    points = _finite(xy)
    if points.ndim != 2 or points.shape[1] != 2 or len(points) < 2:
        raise ValueError("Expected two or more (x,y) coordinates.")
    return np.array([axes.c2p(float(x), float(y)) for x, y in points])


def experiment_fingerprint(parameters: dict) -> str:
    """Match the reference course's sorted JSON fingerprints for shared default runs."""
    return hashlib.sha256(json.dumps(parameters, sort_keys=True, allow_nan=False).encode()).hexdigest()[:16]


def check_experiment(timing, key, parameters):
    """Check a lab's default inputs against the recorded video before interactive edits."""
    if timing.get("experiments", {}).get(key) != experiment_fingerprint(parameters):
        raise ValueError(f"{key}: video and lab defaults differ or the video lacks a fingerprint.")
