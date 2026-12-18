from types import SimpleNamespace

import numpy as np
import pytest

from course_kit.science import (
    check_experiment,
    covariance_ellipse,
    experiment_fingerprint,
    gaussian,
    projected,
    sensor_ray,
    uncertainty_band,
)


def test_density_and_units():
    x = np.linspace(-10, 10, 2001)
    assert gaussian(x, 0, 1).sum() * 0.01 == pytest.approx(1)
    assert gaussian(100, 100, 200) == pytest.approx(gaussian(1, 1, 2) / 100)
    for sigma in [0, -1, float("nan")]:
        with pytest.raises(ValueError):
            gaussian(x, 0, sigma)


def test_covariance_contours():
    center = [1, -2]
    matrix = [[4, 1], [1, 2]]
    points = covariance_ellipse(center, matrix)
    diff = points - center
    np.testing.assert_allclose(np.sum((diff @ np.linalg.inv(matrix)) * diff, axis=1), 4)
    np.testing.assert_equal(points[0], points[-1])
    singular = covariance_ellipse(center, [[1, 0], [0, 0]])
    assert np.all(singular[:, 1] == -2)
    assert np.all(covariance_ellipse(center, np.zeros((2, 2))) == center)
    for invalid in [[[1, 2], [0, 1]], [[1, 2], [2, 1]], np.eye(3)]:
        with pytest.raises(ValueError):
            covariance_ellipse(center, invalid)


def test_scaled_axes_and_sensor():
    axes = SimpleNamespace(c2p=lambda x, y: (3 * x + 1, y / 2 - 5, 0))
    np.testing.assert_allclose(projected(axes, sensor_ray([1, 0], 4, np.pi / 2)), [[4, -5, 0], [4, -3, 0]])
    points = projected(axes, covariance_ellipse([0, 0], np.eye(2)))
    np.testing.assert_allclose(np.ptp(points, axis=0), [12, 2, 0])
    with pytest.raises(ValueError):
        sensor_ray([0, 0], -1, 0)


def test_band_and_fingerprints():
    np.testing.assert_equal(uncertainty_band([0, 1], [0, 0], [1, 2]), [[0, 1], [1, 2], [1, 0], [0, 0], [0, 1]])
    with pytest.raises(ValueError):
        uncertainty_band([0, 1], [0, 3], [1, 2])
    timing = {"experiments": {"gain": experiment_fingerprint({"P": 9, "R": 4})}}
    check_experiment(timing, "gain", {"R": 4, "P": 9})
    with pytest.raises(ValueError):
        check_experiment(timing, "gain", {"P": 9, "R": 20})
