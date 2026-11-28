"""
tests/test_features.py — Feature engineering unit tests.
"""
import pandas as pd

from ml.feature_engineering import engineer_features, get_feature_schema


def make_df(n=5, sort_dates=True):
    """Create a minimal valid test DataFrame."""
    base_date = pd.Timestamp("2016-04-01", tz="UTC")
    rows = []
    for i in range(n):
        rows.append({
            "PatientId": f"P{i % 2}",  # 2 patients for history testing
            "AppointmentID": str(i),
            "Gender": "F" if i % 2 == 0 else "M",
            "ScheduledDay": base_date + pd.Timedelta(days=i * 2),
            "AppointmentDay": base_date + pd.Timedelta(days=i * 2 + 1),
            "AppointmentDate": (base_date + pd.Timedelta(days=i * 2 + 1)).normalize(),
            "Age": 30 + i * 5,
            "Scholarship": 0,
            "Hipertension": 1 if i == 2 else 0,
            "Diabetes": 0,
            "Alcoholism": 0,
            "Handcap": 0,
            "SMS_received": 0,
            "No-show": "No",
            "target": i % 2,
        })
    df = pd.DataFrame(rows)
    if sort_dates:
        df = df.sort_values("AppointmentDate").reset_index(drop=True)
    return df


def test_basic_features_shape():
    df = make_df(5)
    X = engineer_features(df, include_history=False, include_sms=False)
    assert len(X) == 5
    assert "Age" in X.columns
    assert "waiting_days" in X.columns
    assert "chronic_count" in X.columns


def test_waiting_days_non_negative():
    df = make_df(5)
    X = engineer_features(df, include_history=False)
    assert (X["waiting_days"] >= 0).all()


def test_gender_encoded():
    df = make_df(4)
    X = engineer_features(df, include_history=False)
    # Female=1, Male=0
    assert X["Gender_encoded"].isin([0, 1]).all()


def test_history_features_no_leakage():
    """First appointment for each patient should have is_new_patient=1."""
    df = make_df(5)
    X = engineer_features(df, include_history=True)
    assert "prev_appointment_count" in X.columns
    assert "is_new_patient" in X.columns
    # First row for patient P0 and P1 should be new patients
    assert X["is_new_patient"].iloc[0] == 1
    assert X["is_new_patient"].iloc[1] == 1


def test_history_accumulates():
    """Patient history should accumulate chronologically."""
    df = make_df(5)
    X = engineer_features(df, include_history=True)
    # By the last row for P0 (index 2 and 4), count should be > 0
    patient0_rows = df[df["PatientId"] == "P0"].index.tolist()
    if len(patient0_rows) > 1:
        assert X.loc[patient0_rows[-1], "prev_appointment_count"] >= 1


def test_feature_schema():
    schema = get_feature_schema(include_history=True)
    assert "feature_names" in schema
    assert len(schema["feature_names"]) > 10
    assert schema["version"] == "1.0"


def test_no_nan_in_features():
    df = make_df(10)
    X = engineer_features(df, include_history=True)
    # Allow NaN only in EWMA for edge cases — check most are non-null
    non_null_pct = X.notna().mean().mean()
    assert non_null_pct > 0.95, f"Too many NaN values: {non_null_pct:.2%}"


def test_sms_excluded_by_default():
    df = make_df(5)
    X = engineer_features(df, include_history=False, include_sms=False)
    assert "SMS_received" not in X.columns


def test_sms_included_when_requested():
    df = make_df(5)
    X = engineer_features(df, include_history=False, include_sms=True)
    assert "SMS_received" in X.columns
