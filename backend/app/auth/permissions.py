"""
backend/app/auth/permissions.py — Central permission map.

Single source of truth for the RBAC matrix. Never scatter role strings
or permission checks across route files — reference this module instead.
"""
from __future__ import annotations

from enum import StrEnum


# ── Permissions ────────────────────────────────────────────────────────
class Permission(StrEnum):
    DASHBOARD_VIEW = "dashboard:view"
    PREDICT_INDIVIDUAL = "predict:individual"
    EXPLAIN_VIEW = "explain:view"
    PREDICT_UNCERTAINTY = "predict:uncertainty"
    PREDICT_BATCH = "predict:batch"
    INTERVENTIONS_PLAN = "interventions:plan"
    APPOINTMENTS_VIEW = "appointments:view"
    APPOINTMENTS_CREATE = "appointments:create"
    APPOINTMENTS_DELETE = "appointments:delete"
    PATIENTS_VIEW = "patients:view"
    PATIENTS_VIEW_LIMITED = "patients:view_limited"
    DATASET_VIEW = "dataset:view"
    MODELS_VIEW = "models:view"
    ABLATION_VIEW = "models:ablation"
    FAIRNESS_VIEW = "fairness:view"
    MONITORING_VIEW = "monitoring:view"
    LIMITATIONS_VIEW = "limitations:view"
    SIMULATOR_RUN = "simulator:run"
    REPORTS_EXPORT = "reports:export"
    ADMIN_RETRAIN = "admin:retrain"
    ADMIN_USERS = "admin:users"
    USERS_APPROVE = "users:approve"
    ADMIN_AUDIT = "admin:audit"


# ── Roles ──────────────────────────────────────────────────────────────
class Role(StrEnum):
    ADMIN = "admin"
    CLINICIAN = "clinician"
    CARE_COORDINATOR = "care_coordinator"
    FRONT_DESK = "front_desk"
    ANALYST = "analyst"
    VIEWER = "viewer"


# ── Matrix ─────────────────────────────────────────────────────────────
# This is THE canonical mapping.  Tests derive expected results from it.
_P = Permission

ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.ADMIN: frozenset(_P),  # every permission

    Role.CLINICIAN: frozenset({
        _P.DASHBOARD_VIEW,
        _P.PREDICT_INDIVIDUAL,
        _P.EXPLAIN_VIEW,
        _P.PREDICT_UNCERTAINTY,
        _P.INTERVENTIONS_PLAN,
        _P.APPOINTMENTS_VIEW,
        _P.PATIENTS_VIEW,
        _P.LIMITATIONS_VIEW,
        _P.REPORTS_EXPORT,
    }),

    Role.CARE_COORDINATOR: frozenset({
        _P.DASHBOARD_VIEW,
        _P.PREDICT_INDIVIDUAL,
        _P.EXPLAIN_VIEW,
        _P.PREDICT_UNCERTAINTY,
        _P.PREDICT_BATCH,
        _P.INTERVENTIONS_PLAN,
        _P.APPOINTMENTS_VIEW,
        _P.APPOINTMENTS_CREATE,
        _P.PATIENTS_VIEW,
        _P.LIMITATIONS_VIEW,
        _P.SIMULATOR_RUN,
        _P.REPORTS_EXPORT,
    }),

    Role.FRONT_DESK: frozenset({
        _P.DASHBOARD_VIEW,
        _P.PREDICT_INDIVIDUAL,
        _P.APPOINTMENTS_VIEW,
        _P.APPOINTMENTS_CREATE,
        _P.PATIENTS_VIEW_LIMITED,
    }),

    Role.ANALYST: frozenset({
        _P.DASHBOARD_VIEW,
        _P.DATASET_VIEW,
        _P.MODELS_VIEW,
        _P.ABLATION_VIEW,
        _P.FAIRNESS_VIEW,
        _P.MONITORING_VIEW,
        _P.LIMITATIONS_VIEW,
        _P.SIMULATOR_RUN,
        _P.REPORTS_EXPORT,
    }),

    Role.VIEWER: frozenset({
        _P.DASHBOARD_VIEW,
        _P.DATASET_VIEW,
        _P.MODELS_VIEW,
        _P.LIMITATIONS_VIEW,
    }),
}


def has_permission(role: str, perm: Permission) -> bool:
    """Check whether a role has a specific permission."""
    try:
        r = Role(role)
    except ValueError:
        return False
    return perm in ROLE_PERMISSIONS.get(r, frozenset())


# ── Route → Permission mapping (for parameterised tests) ──────────────
# Maps (method, path_prefix) → required permission.
ROUTE_PERMISSION_MAP: list[tuple[str, str, Permission]] = [
    ("GET",  "/api/dashboard",           _P.DASHBOARD_VIEW),
    ("GET",  "/api/dataset/summary",     _P.DATASET_VIEW),
    ("POST", "/api/predict",             _P.PREDICT_INDIVIDUAL),
    ("POST", "/api/predict/batch",       _P.PREDICT_BATCH),
    ("GET",  "/api/predict/template",    _P.PREDICT_BATCH),
    ("POST", "/api/explain",             _P.EXPLAIN_VIEW),
    ("GET",  "/api/explain/global",      _P.EXPLAIN_VIEW),
    ("GET",  "/api/models",              _P.MODELS_VIEW),
    ("GET",  "/api/models/metrics",      _P.MODELS_VIEW),
    ("GET",  "/api/models/ablation",     _P.ABLATION_VIEW),
    ("GET",  "/api/models/metadata",     _P.MODELS_VIEW),
    ("GET",  "/api/models/feature-importance", _P.MODELS_VIEW),
    ("GET",  "/api/fairness",            _P.FAIRNESS_VIEW),
    ("GET",  "/api/monitoring/status",   _P.MONITORING_VIEW),
    ("POST", "/api/monitoring/drift",    _P.MONITORING_VIEW),
    ("POST", "/api/simulator",           _P.SIMULATOR_RUN),
    ("POST", "/api/interventions/plan",  _P.INTERVENTIONS_PLAN),
    ("GET",  "/api/appointments",        _P.APPOINTMENTS_VIEW),
    ("POST", "/api/appointments",        _P.APPOINTMENTS_CREATE),
    ("GET",  "/api/auth/users",          _P.ADMIN_USERS),
    ("GET",  "/api/admin/signups",       _P.USERS_APPROVE),
    ("GET",  "/api/audit",               _P.ADMIN_AUDIT),
]
