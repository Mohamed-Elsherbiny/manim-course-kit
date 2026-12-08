### Coding exercises

Learners also implement the methods in Python. A chapter's optional `exercises` add a **Code it**
step after its activity: an editor that runs Python in the learner's browser (Pyodide: NumPy, SciPy,
Matplotlib and pandas are available), a Check button that runs hidden tests, hints, and the
solution after the first check. The same exercises download as a Jupyter notebook. Follow the skill
`build-exercise`.

```json
"exercises": [
  {
    "id": "gain",
    "title": "Estimate the gain from a step response",
    "prompt": "Write `estimate_gain(t, y, step)`: the steady-state gain of a step response ...",
    "starter": "import numpy as np\n\n\ndef estimate_gain(t, y, step=1.0):\n    # average the last samples of y\n    return 0.0\n",
    "solution": "import numpy as np\n\n\ndef estimate_gain(t, y, step=1.0):\n    return float(np.mean(y[-20:])) / step\n",
    "tests": "import numpy as np\n\n\ndef test_noise_free():\n    t = np.linspace(0, 10, 201)\n    y = 2 * (1 - np.exp(-t / 1.5))\n    assert abs(estimate_gain(t, y) - 2) < 0.02, 'For y = 2 (1 - exp(-t / 1.5)) the gain is 2.'\n",
    "hints": ["After the transient, y stays close to K times the step.", "np.mean(y[-20:]) averages the last 20 samples."]
  }
]
```

Rules:

- One to three exercises per chapter, each a small function (or a few) that implements what the
  chapter teaches, in the course's notation and with the numerical core's conventions. Prefer
  functions over scripts, so the tests can call them.
- `starter` runs without errors and fails at least one test (stubs that return a placeholder, with
  `# TODO` comments); `solution` passes every test. `tests` defines `test_*` functions with plain
  `assert`s whose messages tell the learner what is wrong and what to look at (they are the
  feedback). Tests build their own inputs, are deterministic (fixed seeds) and finish in about a
  second.
- Exercises are standard-library, NumPy, SciPy, Matplotlib or pandas code, never the course
  package (it is not available in the browser). Extra pure-Python packages go in `packages`.
- Data files are small (at most 2 MB per exercise), live under `data/<part>/` and are listed in
  `data` (course-relative paths); the code opens them by file name (`np.loadtxt("step.csv", ...)`).
- `prompt` (Markdown, `$...$` math allowed) names the function, its arguments and what it returns.
  Hints go from a nudge to the method. A plot in the starter (`plt.plot`, `plt.show()`) is shown.
- Run `uv run course-kit exercises check --part <part>`: every solution passes, every starter fails.
