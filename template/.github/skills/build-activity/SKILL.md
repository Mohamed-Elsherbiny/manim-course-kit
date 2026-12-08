---
name: build-activity
description: "Build or fix an interactive Streamlit activity (lab) for a course-kit course: session-state keys, explicit fit buttons, invalidation, Plotly charts, teacher views and AppTest tests. Use when creating or changing an Explore step, lab, slider, chart or activity."
---

# Build a Streamlit activity

Activities live in `src/<course package>/ui/` (one module per part for large parts) and are
registered in the `LABS` mapping that `ui/labs.py:render_lab(activity_id)` dispatches to; the
lesson shell (course-kit) draws everything around them.

## Pattern

```python
from course_kit.ui import state  # or the course's ui/state.py, which re-exports it


def lab_p0na02() -> None:
    state.init("p0na02_noise", 0.0)  # before the widget; no value=
    st.radio("Noise", [0.0, 0.02], key="p0na02_noise", horizontal=True)
    st.button("Fit to training data", on_click=_fit, key="p0na02_fit", type="primary")
    fit = st.session_state.get("p0na02_fit_result")
    if fit and fit.is_stale(current_training_record()):  # settings changed: invalidate
        st.session_state.pop("p0na02_fit_result")
        st.warning("Training data changed, so the previous fit was invalidated. Fit again.")
    ...
    if state.teacher_mode():
        ...  # simulator truth, answer hints
```

## Rules

- Prefix every key with the lowercase activity id (`p0na02_...`): "Reset this chapter's activity"
  clears that prefix.
- Initialize keys with `state.init`, never pass `value=` as well; change widget values only in
  callbacks (`on_click`, `on_change`).
- Estimation runs only from an explicit button, on the training record only. Cache deterministic
  experiments and fits with `st.cache_data` keyed by every setting and seed.
- Plot with Plotly using the course's color meanings plus distinct dashes/markers and legends.
- Offer learner CSV/JSON downloads where the specification says so (teacher files only in teacher
  mode). No Manim, TeX, video or speech work in the app.
- Each activity needs `try_this` and `teacher_notes` in `lesson.json`.

## Test

Add Streamlit `AppTest` tests in `tests/test_app_<part>.py`: navigate to the chapter, set widgets,
click the fit button, assert on session state and rendered text, check invalidation and reset,
and check teacher-only content is hidden for learners. Run `uv run pytest tests/test_app_<part>.py`.
