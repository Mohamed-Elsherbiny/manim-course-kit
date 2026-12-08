"""Example numerical core: a first-order step response and a seeded measured record.

Replace this module with your subject's models and experiments, keeping the rules that make the
videos and the app agree: no Streamlit or Manim imports here, every record is generated from a
configuration with a fixed seed, and every configuration has a fingerprint.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass

import numpy as np
from scipy.optimize import least_squares


@dataclass(frozen=True)
class FirstOrder:
    gain: float
    tau: float

    def step_response(self, t: np.ndarray, amplitude: float = 1.0) -> np.ndarray:
        return amplitude * self.gain * (1.0 - np.exp(-np.asarray(t, float) / self.tau))


@dataclass(frozen=True)
class RecordConfig:
    record_id: str = "P1-EXAMPLE"
    role: str = "training"
    gain: float = 2.0
    tau: float = 1.5
    amplitude: float = 1.0
    t_end: float = 8.0
    dt: float = 0.05
    noise: float = 0.05
    seed: int = 101

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()[:16]


@dataclass(frozen=True)
class Record:
    config: RecordConfig
    time: np.ndarray
    input: np.ndarray
    measured: np.ndarray
    clean: np.ndarray

    @property
    def fingerprint(self) -> str:
        return self.config.fingerprint


def generate_record(cfg: RecordConfig) -> Record:
    """Unit-amplitude step at t = 0 applied to the true model, plus seeded Gaussian noise."""
    t = np.arange(round(cfg.t_end / cfg.dt) + 1) * cfg.dt
    u = np.full(t.size, cfg.amplitude)
    clean = FirstOrder(cfg.gain, cfg.tau).step_response(t, cfg.amplitude)
    noise = np.random.default_rng(cfg.seed).normal(0.0, cfg.noise, t.size) if cfg.noise > 0 else 0.0
    return Record(cfg, t, u, clean + noise, clean)


def fit_first_order(time: np.ndarray, amplitude: float, measured: np.ndarray) -> FirstOrder:
    """Least-squares estimate of gain and time constant from a measured step record only."""

    def residual(p: np.ndarray) -> np.ndarray:
        return FirstOrder(p[0], p[1]).step_response(time, amplitude) - measured

    sol = least_squares(residual, x0=[1.0, 1.0], bounds=([0.01, 0.01], [100.0, 100.0]))
    return FirstOrder(float(sol.x[0]), float(sol.x[1]))
