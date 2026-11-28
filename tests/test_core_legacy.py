"""
tests/test_core_legacy.py — Preserves the original core.py tests.
"""
import numpy as np
import pandas as pd
import pytest

from core import features, impact, intervention, metrics, threshold


def row():
    return pd.DataFrame([
        dict(
            Age=35,
            Gender="F",
            ScheduledDay="2016-05-01",
            AppointmentDay="2016-05-03",
            Scholarship=0,
            Hipertension=0,
            Diabetes=0,
            Alcoholism=0,
            Handcap=0,
        )
    ])


def test_wait():
    assert features(row()).waiting_days.iloc[0] == 2


@pytest.mark.parametrize(
    "column,value",
    [
        ("Age", -1),
        ("Age", 116),
        ("Gender", "X"),
        ("AppointmentDay", "2015-01-01"),
        ("ScheduledDay", "bad"),
        ("Diabetes", 2),
    ],
)
def test_invalid(column, value):
    d = row()
    d[column] = value
    with pytest.raises(ValueError):
        features(d)


def test_metrics():
    assert metrics(np.array([0, 1]), np.array([0.1, 0.9]))["f1"] == 1


def test_threshold():
    assert 0.01 <= threshold(np.array([0, 1]), np.array([0.1, 0.9])) <= 0.99


def test_impact():
    assert impact(1000, 0.2, 0.25, 500) == (50, 25000)


def test_invalid_impact():
    with pytest.raises(ValueError):
        impact(10, 1.2, 0.5, 100)


def test_intervention():
    assert "confirmation" in intervention(0.8, 0.5)
