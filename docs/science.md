# Share calculations between lessons and labs

Keep physical quantities in their original units until the final drawing step. Use `course_kit.science` in the numerical core or learner app. The separate `course_kit.video.science` module imports Manim.

| Numerical helper | Manim helper | Convention |
| --- | --- | --- |
| gaussian | density | Standard deviation in x units, density in inverse x units |
| covariance_ellipse | ellipse | A 2 by 2 positive semidefinite covariance and a sigma multiplier, not a probability |
| uncertainty_band | band | Increasing x, with matching lower and upper vectors |
| sensor_ray | sensor | Nonnegative distance and counterclockwise bearing in radians |
| projected | path | Two coordinates per point, converted through the supplied axes |

The Manim module also provides `matrix(values, units="m²")` for a numeric matrix with one common unit, and `block_chain(["Predict", "Update"])` for a directed row of labeled boxes. Use separate labels for matrices with mixed units.

```python
from course_kit.video.science import density, ellipse

prior = density(axes, mean=24, sigma=3, color="#56B4E9", x_range=(14, 38))
region = ellipse(map_axes, [2, 1], [[4, 1], [1, 2]], "#E69F00", n_sigma=2)
```

All curves are sampled in data coordinates. Unequal horizontal and vertical scales are applied point by point. A zero covariance produces a point, a rank-one covariance a line. Negative eigenvalues beyond roundoff are rejected.

## Verify the default run

Define one function in the course's shared numerical core that returns a JSON-compatible dictionary of default inputs. Include units in names, seeds, dataset versions or source checksums and every constant that affects the result. In a NarratedScene use

```python
from course_kit.science import experiment_fingerprint

self.record_experiment("position", experiment_fingerprint(defaults()))
```

After packaging, verify the timing metadata against the same defaults in a course test or before interactive edits.

```python
import json
from course_kit.science import check_experiment

timing = json.loads(chapter.timing_path.read_text(encoding="utf-8"))
check_experiment(timing, "position", defaults())
```

The short fingerprint detects configuration drift. It does not prove that the calculation is correct. Keep numerical tests and compare displayed outputs separately. Existing courses with custom fingerprint functions can retain them.
