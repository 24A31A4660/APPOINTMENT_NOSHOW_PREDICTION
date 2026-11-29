"""Initial SlotWise schema (users, audit_log, appointments, interventions).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-29 00:00:00
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "users" not in existing_tables:
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("username", sa.String(100), nullable=False, unique=True),
            sa.Column("password_hash", sa.Text(), nullable=False),
            sa.Column("role", sa.String(50), nullable=False, server_default=""),
            sa.Column("full_name", sa.String(150), nullable=False, server_default=""),
            sa.Column("email", sa.String(254), nullable=True),
            sa.Column("status", sa.String(30), nullable=False, server_default="active"),
            sa.Column("requested_role", sa.String(50), nullable=True),
            sa.Column("rejection_reason", sa.Text(), nullable=True),
            sa.Column("approved_by", sa.Integer(), nullable=True),
            sa.Column("approved_at", sa.String(64), nullable=True),
            sa.Column("is_active", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("created_at", sa.String(64), nullable=False, server_default=sa.func.current_timestamp()),
            sa.Column("updated_at", sa.String(64), nullable=False, server_default=sa.func.current_timestamp()),
        )
    else:
        existing_cols = {c["name"] for c in inspector.get_columns("users")}
        for col_name, col_type in [
            ("full_name", sa.String(150)),
            ("email", sa.String(254)),
            ("status", sa.String(30)),
            ("requested_role", sa.String(50)),
            ("rejection_reason", sa.Text()),
            ("approved_by", sa.Integer()),
            ("approved_at", sa.String(64)),
        ]:
            if col_name not in existing_cols:
                op.add_column("users", sa.Column(col_name, col_type, nullable=True))

    user_indexes = {idx["name"] for idx in sa.inspect(bind).get_indexes("users")}
    if "idx_users_status" not in user_indexes:
        op.create_index("idx_users_status", "users", ["status"])
    if "idx_users_email_unique" not in user_indexes:
        if bind.dialect.name == "sqlite":
            op.execute(
                sa.text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_unique "
                    "ON users(lower(email)) WHERE email IS NOT NULL AND email != ''"
                )
            )
        else:
            op.execute(
                sa.text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_unique "
                    "ON users (lower(email)) WHERE email IS NOT NULL AND email <> ''"
                )
            )

    if "audit_log" not in existing_tables:
        op.create_table(
            "audit_log",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.Integer(), nullable=True),
            sa.Column("username", sa.String(100), nullable=True),
            sa.Column("action", sa.String(120), nullable=False),
            sa.Column("resource", sa.String(200), nullable=True),
            sa.Column("outcome", sa.String(40), nullable=False, server_default="success"),
            sa.Column("detail", sa.Text(), nullable=True),
            sa.Column("ip_address", sa.String(64), nullable=True),
            sa.Column("timestamp", sa.String(64), nullable=False, server_default=sa.func.current_timestamp()),
        )
    audit_indexes = {idx["name"] for idx in sa.inspect(bind).get_indexes("audit_log")}
    if "idx_audit_timestamp" not in audit_indexes:
        op.create_index("idx_audit_timestamp", "audit_log", ["timestamp"])
    if "idx_audit_user" not in audit_indexes:
        op.create_index("idx_audit_user", "audit_log", ["user_id"])

    if "appointments" not in existing_tables:
        op.create_table(
            "appointments",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("patient_id", sa.String(100), nullable=False),
            sa.Column("patient_name", sa.String(150), nullable=True),
            sa.Column("gender", sa.String(8), nullable=True),
            sa.Column("age", sa.Integer(), nullable=True),
            sa.Column("scheduled_day", sa.String(64), nullable=True),
            sa.Column("appointment_day", sa.String(64), nullable=True),
            sa.Column("neighbourhood", sa.String(120), nullable=True),
            sa.Column("scholarship", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("hipertension", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("diabetes", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("alcoholism", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("handcap", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("status", sa.String(40), nullable=False, server_default="scheduled"),
            sa.Column("prob_noshow", sa.Float(), nullable=True),
            sa.Column("risk_category", sa.String(40), nullable=True),
            sa.Column("intervention", sa.Text(), nullable=True),
            sa.Column("created_at", sa.String(64), nullable=False, server_default=sa.func.current_timestamp()),
            sa.Column("updated_at", sa.String(64), nullable=False, server_default=sa.func.current_timestamp()),
        )
    apt_indexes = {idx["name"] for idx in sa.inspect(bind).get_indexes("appointments")}
    if "idx_appointments_day" not in apt_indexes:
        op.create_index("idx_appointments_day", "appointments", ["appointment_day"])
    if "idx_appointments_risk" not in apt_indexes:
        op.create_index("idx_appointments_risk", "appointments", ["risk_category"])

    if "interventions" not in existing_tables:
        op.create_table(
            "interventions",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("appointment_id", sa.String(100), nullable=False),
            sa.Column("patient_id", sa.String(100), nullable=False),
            sa.Column("risk_category", sa.String(40), nullable=False),
            sa.Column("prob_noshow", sa.Float(), nullable=False),
            sa.Column("recommended_action", sa.String(120), nullable=False),
            sa.Column("estimated_cost", sa.Float(), nullable=False, server_default="0"),
            sa.Column("created_by", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.String(64), nullable=False, server_default=sa.func.current_timestamp()),
        )
    int_indexes = {idx["name"] for idx in sa.inspect(bind).get_indexes("interventions")}
    if "idx_interventions_appointment" not in int_indexes:
        op.create_index("idx_interventions_appointment", "interventions", ["appointment_id"])


def downgrade() -> None:
    op.drop_table("interventions")
    op.drop_table("appointments")
    op.drop_table("audit_log")
    op.drop_table("users")
