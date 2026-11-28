"""
tests/test_preprocessing.py — Data quality and preprocessing tests.
"""
from pathlib import Path

import numpy as np
import pytest

from ml.preprocessing import chronological_split, load_and_validate

RAW_CSV = Path("data/raw/KaggleV2-May-2016.csv")


@pytest.fixture(scope="module")
def clean_df():
    if not RAW_CSV.exists():
        pytest.skip("Real dataset not available")
    df, report = load_and_validate(str(RAW_CSV))
    return df, report


def test_dataset_loads(clean_df):
    df, report = clean_df
    assert len(df) > 100_000, "Expected ~110k rows"
    assert "target" in df.columns
    assert report["total_rows_clean"] > 0


def test_target_binary(clean_df):
    df, _ = clean_df
    assert set(df["target"].unique()).issubset({0, 1})


def test_no_negative_ages(clean_df):
    df, _ = clean_df
    assert (df["Age"] >= 0).all()
    assert (df["Age"] <= 115).all()


def test_no_retrograde_dates(clean_df):
    df, _ = clean_df
    assert (df["AppointmentDate"] >= df["ScheduledDay"].dt.normalize()).all()


def test_gender_values(clean_df):
    df, _ = clean_df
    assert set(df["Gender"].unique()).issubset({"M", "F"})


def test_chronological_split(clean_df):
    df, _ = clean_df
    splits = chronological_split(df)
    assert set(splits.keys()) == {"train", "val", "cal", "test"}
    for name, idx in splits.items():
        assert len(idx) > 0, f"Empty {name} split"
        y = df["target"].iloc[idx].values
        assert len(np.unique(y)) == 2, f"Only one class in {name} split"


def test_quality_report(clean_df):
    _, report = clean_df
    assert "noshow_rate" in report
    assert 0.1 < report["noshow_rate"] < 0.5
    assert "dataset_fingerprint" in report
    assert len(report["dataset_fingerprint"]) == 64


def test_split_no_overlap(clean_df):
    df, _ = clean_df
    splits = chronological_split(df)
    all_indices = []
    for idx in splits.values():
        all_indices.extend(idx.tolist())
    assert len(all_indices) == len(set(all_indices)), "Overlapping splits!"
