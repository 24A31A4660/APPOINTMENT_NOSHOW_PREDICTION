"""backend/app/api/appointments.py — Appointment management (SQLite demo records)."""
from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from backend.app.auth.database import write_audit
from backend.app.auth.dependencies import require_permission
from backend.app.auth.permissions import Permission

logger = logging.getLogger(__name__)
router = APIRouter(tags=["appointments"])

DB_PATH = Path("data/appointments.db")


def get_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    _init_db(conn)
    return conn


def _init_db(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id TEXT NOT NULL,
            patient_name TEXT,
            gender TEXT,
            age INTEGER,
            scheduled_day TEXT,
            appointment_day TEXT,
            neighbourhood TEXT,
            scholarship INTEGER DEFAULT 0,
            hipertension INTEGER DEFAULT 0,
            diabetes INTEGER DEFAULT 0,
            alcoholism INTEGER DEFAULT 0,
            handcap INTEGER DEFAULT 0,
            status TEXT DEFAULT 'scheduled',
            prob_noshow REAL,
            risk_category TEXT,
            intervention TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now'))
        )
    """)
    conn.commit()


class AppointmentCreate(BaseModel):
    patient_id: str
    patient_name: str | None = None
    gender: str = Field(..., pattern="^[MF]$")
    age: int = Field(..., ge=0, le=115)
    scheduled_day: str
    appointment_day: str
    neighbourhood: str | None = None
    scholarship: int = Field(0, ge=0, le=1)
    hipertension: int = Field(0, ge=0, le=1)
    diabetes: int = Field(0, ge=0, le=1)
    alcoholism: int = Field(0, ge=0, le=1)
    handcap: int = Field(0, ge=0, le=4)


class AppointmentUpdate(BaseModel):
    status: str | None = None
    prob_noshow: float | None = None
    risk_category: str | None = None
    intervention: str | None = None


# ── Limited fields for Front Desk role ─────────────────────────────────
FRONT_DESK_FIELDS = [
    "id", "patient_id", "patient_name", "appointment_day", "scheduled_day",
    "status", "risk_category", "intervention", "created_at",
]


def _filter_for_role(row: dict, role: str) -> dict:
    """Front Desk sees limited fields only."""
    if role == "front_desk":
        return {k: v for k, v in row.items() if k in FRONT_DESK_FIELDS}
    return row


@router.get("/appointments")
def list_appointments(
    request: Request,
    limit: int = 50,
    offset: int = 0,
    risk: str | None = None,
    user: dict = Depends(require_permission(Permission.APPOINTMENTS_VIEW)),
) -> dict[str, Any]:
    conn = get_db()
    try:
        if risk:
            rows = conn.execute(
                "SELECT * FROM appointments WHERE risk_category=? ORDER BY appointment_day LIMIT ? OFFSET ?",
                (risk, limit, offset),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM appointments ORDER BY appointment_day LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        total = conn.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]
        role = user.get("role", "")
        return {
            "total": total,
            "appointments": [_filter_for_role(dict(r), role) for r in rows],
        }
    finally:
        conn.close()


@router.post("/appointments", status_code=201)
def create_appointment(
    req: AppointmentCreate,
    request: Request,
    user: dict = Depends(require_permission(Permission.APPOINTMENTS_CREATE)),
) -> dict[str, Any]:
    conn = get_db()
    try:
        cur = conn.execute("""
            INSERT INTO appointments
            (patient_id, patient_name, gender, age, scheduled_day, appointment_day,
             neighbourhood, scholarship, hipertension, diabetes, alcoholism, handcap)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            req.patient_id, req.patient_name, req.gender, req.age,
            req.scheduled_day, req.appointment_day, req.neighbourhood,
            req.scholarship, req.hipertension, req.diabetes, req.alcoholism, req.handcap,
        ))
        conn.commit()
        row = conn.execute("SELECT * FROM appointments WHERE id=?", (cur.lastrowid,)).fetchone()

        write_audit(
            user.get("id"), user.get("username"), "appointment_created",
            resource=f"appointment:{cur.lastrowid}",
            ip_address=request.client.host if request.client else None,
        )

        role = user.get("role", "")
        return _filter_for_role(dict(row), role)
    finally:
        conn.close()


@router.patch("/appointments/{appointment_id}")
def update_appointment(
    appointment_id: int,
    req: AppointmentUpdate,
    request: Request,
    user: dict = Depends(require_permission(Permission.APPOINTMENTS_CREATE)),
) -> dict[str, Any]:
    conn = get_db()
    try:
        row = conn.execute("SELECT * FROM appointments WHERE id=?", (appointment_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Appointment not found")
        updates = {k: v for k, v in req.model_dump().items() if v is not None}
        if not updates:
            return _filter_for_role(dict(row), user.get("role", ""))
        set_clause = ", ".join(f"{k}=?" for k in updates)
        conn.execute(
            f"UPDATE appointments SET {set_clause}, updated_at=datetime('now') WHERE id=?",
            (*updates.values(), appointment_id),
        )
        conn.commit()

        write_audit(
            user.get("id"), user.get("username"), "appointment_updated",
            resource=f"appointment:{appointment_id}",
            ip_address=request.client.host if request.client else None,
        )

        updated = conn.execute("SELECT * FROM appointments WHERE id=?", (appointment_id,)).fetchone()
        return _filter_for_role(dict(updated), user.get("role", ""))
    finally:
        conn.close()


@router.delete("/appointments/{appointment_id}")
def delete_appointment(
    appointment_id: int,
    request: Request,
    user: dict = Depends(require_permission(Permission.APPOINTMENTS_DELETE)),
) -> dict[str, Any]:
    conn = get_db()
    try:
        row = conn.execute("SELECT * FROM appointments WHERE id=?", (appointment_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Appointment not found")
        conn.execute("DELETE FROM appointments WHERE id=?", (appointment_id,))
        conn.commit()

        write_audit(
            user.get("id"), user.get("username"), "appointment_deleted",
            resource=f"appointment:{appointment_id}",
            ip_address=request.client.host if request.client else None,
        )

        return {"deleted": appointment_id}
    finally:
        conn.close()
