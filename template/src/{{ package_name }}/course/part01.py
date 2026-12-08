"""Part 1 glue: the standard example record and fit used by the activity, the video and the data script."""

from __future__ import annotations

from ..core.example import FirstOrder, Record, RecordConfig, fit_first_order, generate_record

PART_ID = "part01"
DEFAULT_NOISE = 0.05
NOISE_CHOICES = (0.0, 0.05, 0.15)


def record_config(noise: float = DEFAULT_NOISE) -> RecordConfig:
    return RecordConfig(noise=noise)


def default_record(noise: float = DEFAULT_NOISE) -> Record:
    return generate_record(record_config(noise))


def standard_fit(record: Record) -> FirstOrder:
    """Fit from what a learner sees: time, input amplitude and measured output."""
    return fit_first_order(record.time, float(record.input[0]), record.measured)
