"""
tests/test_api.py — FastAPI endpoint tests using TestClient (with RBAC auth).
"""
import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    import backend.app.api.appointments as apt_mod
    import backend.app.auth.database as auth_db
    from backend.app.auth.security import hash_password
    from backend.main import app

    tmp = tmp_path_factory.mktemp("api_test")
    orig_auth = auth_db.AUTH_DB_PATH
    orig_apt = apt_mod.DB_PATH
    auth_db.AUTH_DB_PATH = tmp / "auth.db"
    apt_mod.DB_PATH = tmp / "appointments.db"

    with TestClient(app) as c:
        auth_db.create_user("api_admin", hash_password("TestPass@123"), "admin")
        yield c

    auth_db.AUTH_DB_PATH = orig_auth
    apt_mod.DB_PATH = orig_apt


@pytest.fixture(scope="module")
def admin_headers(client):
    from backend.app.auth.database import get_user_by_username
    from backend.app.auth.security import create_access_token
    user = get_user_by_username("api_admin")
    token = create_access_token(user["id"], user["username"], user["role"])
    return {"Authorization": f"Bearer {token}"}


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert "model_loaded" in data
    assert "version" in data


def test_dashboard(client, admin_headers):
    r = client.get("/api/dashboard", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert "dataset" in data
    assert "model" in data


def test_dataset_summary(client, admin_headers):
    r = client.get("/api/dataset/summary", headers=admin_headers)
    assert r.status_code == 200


def test_models_list(client, admin_headers):
    r = client.get("/api/models", headers=admin_headers)
    assert r.status_code == 200
    assert "models" in r.json() or "status" in r.json()


def test_fairness(client, admin_headers):
    r = client.get("/api/fairness", headers=admin_headers)
    assert r.status_code == 200


def test_monitoring_status(client, admin_headers):
    r = client.get("/api/monitoring/status", headers=admin_headers)
    assert r.status_code == 200


def test_appointments_list(client, admin_headers):
    r = client.get("/api/appointments", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert "appointments" in data
    assert "total" in data


def test_create_appointment(client, admin_headers):
    r = client.post("/api/appointments", headers=admin_headers, json={
        "patient_id": "TEST001",
        "patient_name": "Test Patient",
        "gender": "F",
        "age": 35,
        "scheduled_day": "2016-04-29",
        "appointment_day": "2016-05-03",
    })
    assert r.status_code == 201
    data = r.json()
    assert data["patient_id"] == "TEST001"
    assert data["gender"] == "F"


def test_simulator(client, admin_headers):
    r = client.post("/api/simulator", headers=admin_headers, json={
        "monthly_appointments": 1000,
        "noshow_rate": 0.20,
        "cost_per_missed": 500.0,
        "reminder_cost": 0.5,
        "call_cost": 10.0,
        "staff_capacity_pct": 0.3,
        "intervention_effectiveness": 0.3,
    })
    assert r.status_code == 200
    data = r.json()
    assert "monthly" in data
    assert data["monthly"]["expected_noshows"] == pytest.approx(200.0, rel=0.01)


def test_predict_no_model(client, admin_headers):
    """When model doesn't exist, predict should return 503."""
    from backend.app.core.config import settings
    if settings.model_exists:
        pytest.skip("Model exists — cannot test 503 path")
    r = client.post("/api/predict", headers=admin_headers, json={
        "Gender": "F", "ScheduledDay": "2016-04-29T08:00:00Z",
        "AppointmentDay": "2016-05-03", "Age": 35,
    })
    assert r.status_code == 503


def test_predict_invalid_gender(client, admin_headers):
    r = client.post("/api/predict", headers=admin_headers, json={
        "Gender": "X", "ScheduledDay": "2016-04-29T08:00:00Z",
        "AppointmentDay": "2016-05-03", "Age": 35,
    })
    assert r.status_code == 422


def test_batch_template(client, admin_headers):
    r = client.get("/api/predict/template", headers=admin_headers)
    assert r.status_code == 200
    assert "text/csv" in r.headers["content-type"]


def test_intervention_plan(client, admin_headers):
    r = client.post("/api/interventions/plan", headers=admin_headers, json={
        "appointments": [
            {"appointment_id": "A1", "patient_id": "P1", "prob_noshow": 0.80, "risk_category": "High"},
            {"appointment_id": "A2", "patient_id": "P2", "prob_noshow": 0.15, "risk_category": "Low"},
        ],
        "daily_capacity": 10,
        "reminder_cost": 0.5,
        "call_cost": 10.0,
        "intervention_effectiveness": 0.3,
    })
    assert r.status_code == 200
    data = r.json()
    assert "intervention_queue" in data
    assert "summary" in data
    # High-risk appointment should get intervention
    queue_ids = [q["appointment_id"] for q in data["intervention_queue"]]
    assert "A1" in queue_ids
