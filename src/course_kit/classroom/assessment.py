"""Instructor-only summaries and advisory checks on numerical arrays, never student code."""

import re
from collections import Counter, defaultdict

import numpy as np

from .service import Identity


def scientific(metric, values, limit, reference=None):
    """Use a trusted callable for reference trajectories or predicted measurements."""
    x = np.asarray(values, dtype=float)
    if not x.size or not np.isfinite(x).all() or not np.isfinite(limit) or limit < 0:
        raise ValueError("Invalid input or threshold")
    if metric in {"rmse", "innovation"}:
        expected = np.asarray(reference(), dtype=float)
        if expected.shape != x.shape or not np.isfinite(expected).all():
            raise ValueError("Reference mismatch")
        residual = x - expected
        score = np.sqrt(np.mean(residual**2)) if metric == "rmse" else np.max(abs(residual))
    elif metric in {"stability", "covariance"} and x.ndim == 2 and x.shape[0] == x.shape[1]:
        if metric == "stability":
            score = np.max(abs(np.linalg.eigvals(x)))
        else:
            score = max(np.max(abs(x - x.T)), -np.linalg.eigvalsh((x + x.T) / 2).min())
    else:
        raise ValueError("Expected known metric and compatible input")
    if not np.isfinite(score):
        raise ValueError("Nonfinite result")
    passed = score < limit if metric == "stability" else score <= limit
    return float(score), bool(passed)


def summary(room, viewer):
    rows = room.review(viewer)
    history = room.feedback(viewer, all_students=True)
    counts = defaultdict(Counter)

    def group(owner):
        return counts[room.cohorts.get(owner, "Unassigned")]

    for issuer, subject, work, *_ in rows:
        owner = Identity(issuer, subject)
        totals = group(owner)
        totals["attempts"] += 1
        notes = history.get((owner, work))
        if not notes:
            totals["pending"] += 1
        else:
            for tag in set(re.findall(r"#([\w-]+)", notes[-1][1].casefold())):
                totals["#" + tag] += 1
    with room.database.transaction() as conn:
        for issuer, subject, total in room.database.execute(
            conn,
            "SELECT issuer,subject,SUM(done) FROM kit_progress WHERE course=? GROUP BY issuer,subject",
            (room.course,),
        ):
            group(Identity(issuer, subject))["completed chapters"] += total
    keys = sorted({"attempts", "pending", "completed chapters"}.union(*counts.values()))
    return [{"cohort": name, **{k: c[k] for k in keys}} for name, c in sorted(counts.items())]
