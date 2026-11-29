"""
backend/app/core/schema.py — Shared SQLAlchemy Core schema for SQLite & PostgreSQL.

Covers:
  - users (RBAC accounts + self-registration approval lifecycle)
  - audit_log (security & prediction audit trail)
  - appointments (scheduled appointment records & risk scores)
  - interventions (logged outreach / intervention plans)
"""
from __future__ import annotations

from sqlalchemy import (
    Column,
    Float,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    func,
)

metadata = MetaData()

users_table = Table(
    "users",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("username", String(100), unique=True, nullable=False),
    Column("password_hash", Text, nullable=False),
    Column("role", String(50), nullable=False, server_default=""),
    Column("full_name", String(150), nullable=False, server_default=""),
    Column("email", String(254), nullable=True),
    Column("status", String(30), nullable=False, server_default="active"),
    Column("requested_role", String(50), nullable=True),
    Column("rejection_reason", Text, nullable=True),
    Column("approved_by", Integer, nullable=True),
    Column("approved_at", String(64), nullable=True),
    Column("is_active", Integer, nullable=False, server_default="1"),
    Column("created_at", String(64), nullable=False, server_default=func.current_timestamp()),
    Column("updated_at", String(64), nullable=False, server_default=func.current_timestamp()),
)

Index("idx_users_status", users_table.c.status)

audit_log_table = Table(
    "audit_log",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("user_id", Integer, nullable=True),
    Column("username", String(100), nullable=True),
    Column("action", String(120), nullable=False),
    Column("resource", String(200), nullable=True),
    Column("outcome", String(40), nullable=False, server_default="success"),
    Column("detail", Text, nullable=True),
    Column("ip_address", String(64), nullable=True),
    Column("timestamp", String(64), nullable=False, server_default=func.current_timestamp()),
)

Index("idx_audit_timestamp", audit_log_table.c.timestamp)
Index("idx_audit_user", audit_log_table.c.user_id)

appointments_table = Table(
    "appointments",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("patient_id", String(100), nullable=False),
    Column("patient_name", String(150), nullable=True),
    Column("gender", String(8), nullable=True),
    Column("age", Integer, nullable=True),
    Column("scheduled_day", String(64), nullable=True),
    Column("appointment_day", String(64), nullable=True),
    Column("neighbourhood", String(120), nullable=True),
    Column("scholarship", Integer, nullable=False, server_default="0"),
    Column("hipertension", Integer, nullable=False, server_default="0"),
    Column("diabetes", Integer, nullable=False, server_default="0"),
    Column("alcoholism", Integer, nullable=False, server_default="0"),
    Column("handcap", Integer, nullable=False, server_default="0"),
    Column("status", String(40), nullable=False, server_default="scheduled"),
    Column("prob_noshow", Float, nullable=True),
    Column("risk_category", String(40), nullable=True),
    Column("intervention", Text, nullable=True),
    Column("created_at", String(64), nullable=False, server_default=func.current_timestamp()),
    Column("updated_at", String(64), nullable=False, server_default=func.current_timestamp()),
)

Index("idx_appointments_day", appointments_table.c.appointment_day)
Index("idx_appointments_risk", appointments_table.c.risk_category)

interventions_table = Table(
    "interventions",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("appointment_id", String(100), nullable=False),
    Column("patient_id", String(100), nullable=False),
    Column("risk_category", String(40), nullable=False),
    Column("prob_noshow", Float, nullable=False),
    Column("recommended_action", String(120), nullable=False),
    Column("estimated_cost", Float, nullable=False, server_default="0"),
    Column("created_by", Integer, nullable=True),
    Column("created_at", String(64), nullable=False, server_default=func.current_timestamp()),
)

Index("idx_interventions_appointment", interventions_table.c.appointment_id)
