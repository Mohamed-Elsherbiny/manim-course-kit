---
name: build-exercise
description: "Write or fix the coding exercises of a chapter (the Code it step): starter, solution, tests with learner feedback, hints and data files, run in the learner's browser with Pyodide. Use when adding programming practice, Python exercises, notebooks or 'implement the method' tasks to a chapter."
---

# Build coding exercises

A chapter's optional `exercises` in `content/<part>/lesson.json` add a **Code it** step after its
activity. The learner edits the starter code in the browser, runs it (printed output and
Matplotlib figures are shown) and checks it against hidden tests; hints are always available and
the solution unlocks after the first check. The same exercises download as a Jupyter notebook.
The code runs in the learner's browser (Pyodide), never on the app server.

```json
"exercises": [
  {
    "id": "gain",
    "title": "Estimate the gain from a step response",
    "prompt": "Write `estimate_gain(t, y, step)`: the steady-state gain $K$ of a step response.",
    "starter": "import numpy as np\n\n\ndef estimate_gain(t, y, step=1.0):\n    # TODO: average the last samples of y\n    return 0.0\n",
    "solution": "import numpy as np\n\n\ndef estimate_gain(t, y, step=1.0):\n    return float(np.mean(y[-20:])) / step\n",
    "tests": "import numpy as np\n\n\ndef test_gain():\n    t = np.linspace(0, 10, 201)\n    K = estimate_gain(t, 2 * (1 - np.exp(-t / 1.5)))\n    assert abs(K - 2) < 0.02, f'The gain of y = 2 (1 - exp(-t / 1.5)) is 2 (got {K:.3f}).'\n",
    "hints": ["The output settles at K times the step.", "np.mean(y[-20:]) averages the last 20 samples."],
    "data": ["data/part01/step.csv"],
    "packages": []
  }
]
```

## Rules

- **What to ask.** One to three exercises per chapter. Each implements what the chapter teaches
  (an estimator, a filter step, a simulation, a fit) as small functions in the course's notation.
  Prefer functions over scripts, so tests can call them; a few lines at the end may run them on
  example data and plot the result.
- **Starter** runs without errors and fails at least one test: real signatures and docstrings,
  `# TODO` comments and placeholder return values. **Solution** passes every test.
- **Tests** define top-level `test_*` functions with plain `assert`s. The assertion message is
  the learner's feedback: say what is wrong and what to look at, with the value found
  (`f"... (got {K:.3f})"`). Tests build their own inputs, use fixed seeds and run in about a
  second. They run after the learner's code, in the same namespace.
- **Libraries.** Standard library, NumPy, SciPy, Matplotlib and pandas are available in the
  browser. Never import the course package: it does not exist there. Extra pure-Python packages go
  in `packages` (installed with micropip).
- **Data** files are small (at most 2 MB per exercise), live under `data/<part>/` and are listed
  in `data` as course-relative paths. They are copied next to the code, so it opens them by file
  name: `np.loadtxt("step.csv", delimiter=",", skiprows=1)`.
- **Prompt** (Markdown, `$...$` math) names the functions, their arguments and what they return.
  **Hints** go from a nudge to the method; never paste the solution into a hint.
- `id`: letters, digits, `_` or `-`, unique in the chapter. Session keys use it, so renaming it
  resets the learners' work in a running session.

## Check

```
uv run course-kit validate                         # shape, Python syntax, test_ functions, data files
uv run course-kit exercises check --part part01    # every solution passes, every starter fails
uv run course-kit exercises notebooks --part part01   # optional: notebooks/part01/<chapter>.ipynb
uv run course-kit scripts --part part01            # the readable script lists the exercises
```

`tests/test_exercises.py` runs the same check under pytest. Open the chapter in the app and press
Run and Check once: the first run loads Python in the browser.
