"""Interactive activities, dispatched by ``render_lab(activity_id)``.

Sliders only change numbers, run a short computation and redraw a Plotly chart. Estimation runs
only after an explicit button press. No Manim, TeX, video or speech work happens here.
"""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st
from course_kit.ui import state

from ..core.example import FirstOrder, Record
from ..course import part01 as c1

ss = st.session_state
# Okabe-Ito colors with one meaning each (same as animations/common.py); never color alone.
INPUT, MEASURED, MODEL, FIT = "#56B4E9", "#E69F00", "#009E73", "#CC79A7"


@st.cache_data(show_spinner=False, max_entries=8)
def _record(noise: float) -> Record:
    return c1.default_record(noise)


def _a01_fit() -> None:
    rec = _record(ss["a01_noise"])
    ss["a01_fit"] = (c1.standard_fit(rec), rec.fingerprint)


def _a01_use_fit() -> None:
    model, _ = ss["a01_fit"]
    ss["a01_K"], ss["a01_tau"] = round(model.gain, 2), round(model.tau, 2)


def lab_a01() -> None:
    state.init("a01_K", 1.0)
    state.init("a01_tau", 1.0)
    state.init("a01_noise", c1.DEFAULT_NOISE)
    st.markdown("Shape the model with the sliders, then let the computer **fit** it to the measured record.")
    c1_, c2_, c3_ = st.columns(3)
    c1_.slider("Gain K", 0.2, 4.0, step=0.05, key="a01_K")
    c2_.slider("Time constant τ [s]", 0.2, 4.0, step=0.05, key="a01_tau")
    c3_.radio("Measurement noise", c1.NOISE_CHOICES, key="a01_noise", horizontal=True)
    rec = _record(ss["a01_noise"])

    b1, b2 = st.columns(2)
    b1.button("Fit K and τ to the record", on_click=_a01_fit, key="a01_fit_btn", type="primary")
    fit = ss.get("a01_fit")
    if fit and fit[1] != rec.fingerprint:
        ss.pop("a01_fit")
        fit = None
        st.warning("The record changed, so the previous fit was invalidated. Fit again.")
    if fit:
        b2.button("Use the fitted values", on_click=_a01_use_fit, key="a01_use")

    guess = FirstOrder(ss["a01_K"], ss["a01_tau"])
    fig = go.Figure()
    fig.add_scatter(x=rec.time, y=rec.input, name="input step u", line={"color": INPUT, "shape": "hv"})
    fig.add_scatter(
        x=rec.time, y=rec.measured, name="measured y", mode="markers", marker={"color": MEASURED, "size": 5}
    )
    fig.add_scatter(x=rec.time, y=guess.step_response(rec.time), name="your model", line={"color": MODEL, "width": 3})
    if fit:
        y_fit = fit[0].step_response(rec.time)
        fig.add_scatter(x=rec.time, y=y_fit, name="fitted model", line={"color": FIT, "dash": "dash", "width": 3})
    fig.update_layout(height=380, xaxis_title="t [s]", yaxis_title="y", margin={"t": 30}, legend={"orientation": "h"})
    st.plotly_chart(fig, key="a01_chart")
    if fit:
        st.success(f"Fitted from the measured record only: K = {fit[0].gain:.3f}, τ = {fit[0].tau:.3f} s.")
    if state.teacher_mode():
        cfg = rec.config
        st.info(
            f"Simulator settings (teacher view): K = {cfg.gain}, τ = {cfg.tau} s, "
            f"noise σ = {cfg.noise}, seed {cfg.seed}."
        )


LABS = {"A01": lab_a01}
_FRAGMENTS = {key: st.fragment(func) for key, func in LABS.items()}


def render_lab(activity_id: str) -> None:
    _FRAGMENTS[activity_id]()
