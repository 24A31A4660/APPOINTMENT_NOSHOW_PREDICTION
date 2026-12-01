"""backend/app/api/appointments.py — Appointment management (PostgreSQL or SQLite)."""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.engine import Engine

from backend.app.auth.database import write_audit
from backend.app.auth.dependencies import require_permission
from backend.app.auth.permissions import Permission
from backend.app.auth.security import get_client_ip
from backend.app.core.db import get_engine, utc_now_str
from backend.app.core.env import PROJECT_ROOT
from backend.app.core.schema import appointments_table, metadata

logger = logging.getLogger(__name__)
router = APIRouter(tags=["appointments"])

_data_dir_env = os.getenv("DATA_DIR", "")
if _data_dir_env:
    _data_dir = Path(_data_dir_env)
    if not _data_dir.is_absolute():
        _data_dir = PROJECT_ROOT / _data_dir
else:
    _data_dir = PROJECT_ROOT / "data"

DB_PATH = _data_dir / "appointments.db"


def _apt_engine() -> Engine:
    engine = get_engine(DB_PATH)
    metadata.create_all(engine, tables=[appointments_table])
    return engine


class AppointmentCreate(BaseModel):
    patient_id: str = Field(..., min_length=1, max_length=100)
    patient_name: str | None = Field(default=None, max_length=150)
    gender: str = Field(..., pattern="^[MF]$")
    age: int = Field(..., ge=0, le=115)
    scheduled_day: str = Field(..., min_length=1, max_length=64)
    appointment_day: str = Field(..., min_length=1, max_length=64)
    neighbourhood: str | None = Field(default=None, max_length=120)
    scholarship: int = Field(0, ge=0, le=1)
    hipertension: int = Field(0, ge=0, le=1)
    diabetes: int = Field(0, ge=0, le=1)
    alcoholism: int = Field(0, ge=0, le=1)
    handcap: int = Field(0, ge=0, le=4)


class AppointmentUpdate(BaseModel):
    status: str | None = Field(default=None, max_length=40)
    prob_noshow: float | None = Field(default=None, ge=0.0, le=1.0)
    risk_category: str | None = Field(default=None, max_length=40)
    intervention: str | None = Field(default=None, max_length=1000)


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
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    risk: str | None = None,
    user: dict = Depends(require_permission(Permission.APPOINTMENTS_VIEW)),
) -> dict[str, Any]:
    engine = _apt_engine()
    filters = []
    if risk:
        filters.append(appointments_table.c.risk_category == risk)

    with engine.connect() as conn:
        stmt = (
            select(appointments_table)
            .where(*filters)
            .order_by(appointments_table.c.appointment_day)
            .limit(limit)
            .offset(offset)
        )
        rows = conn.execute(stmt).all()
        total = int(
            conn.execute(
                select(func.count()).select_from(appointments_table).where(*filters)
            ).scalar_one()
        )
        role = user.get("role", "")
        return {
            "total": total,
            "appointments": [_filter_for_role(dict(r._mapping), role) for r in rows],
        }


@router.post("/appointments", status_code=201)
def create_appointment(
    req: AppointmentCreate,
    request: Request,
    user: dict = Depends(require_permission(Permission.APPOINTMENTS_CREATE)),
) -> dict[str, Any]:
    engine = _apt_engine()
    now = utc_now_str()
    with engine.begin() as conn:
        res = conn.execute(
            appointments_table.insert().values(
                patient_id=req.patient_id,
                patient_name=req.patient_name,
                gender=req.gender,
                age=req.age,
                scheduled_day=req.scheduled_day,
                appointment_day=req.appointment_day,
                neighbourhood=req.neighbourhood,
                scholarship=req.scholarship,
                hipertension=req.hipertension,
                diabetes=req.diabetes,
                alcoholism=req.alcoholism,
                handcap=req.handcap,
                status="scheduled",
                created_at=now,
                updated_at=now,
            )
        )
        new_id = int(res.inserted_primary_key[0])
        row = conn.execute(
            select(appointments_table).where(appointments_table.c.id == new_id)
        ).first()

    write_audit(
        user.get("id"), user.get("username"), "appointment_created",
        resource=f"appointment:{new_id}",
        ip_address=get_client_ip(request),
    )

    role = user.get("role", "")
    return _filter_for_role(dict(row._mapping), role)  # type: ignore[union-attr]


@router.patch("/appointments/{appointment_id}")
def update_appointment(
    appointment_id: int,
    req: AppointmentUpdate,
    request: Request,
    user: dict = Depends(require_permission(Permission.APPOINTMENTS_CREATE)),
) -> dict[str, Any]:
    engine = _apt_engine()
    with engine.begin() as conn:
        row = conn.execute(
            select(appointments_table).where(appointments_table.c.id == appointment_id)
        ).first()
        if not row:
            raise HTTPException(status_code=404, detail="Appointment not found")
        updates = {k: v for k, v in req.model_dump().items() if v is not None}
        if not updates:
            return _filter_for_role(dict(row._mapping), user.get("role", ""))
        updates["updated_at"] = utc_now_str()
        conn.execute(
            appointments_table.update()
            .where(appointments_table.c.id == appointment_id)
            .values(**updates)
        )
        updated = conn.execute(
            select(appointments_table).where(appointments_table.c.id == appointment_id)
        ).first()

    write_audit(
        user.get("id"), user.get("username"), "appointment_updated",
        resource=f"appointment:{appointment_id}",
        ip_address=get_client_ip(request),
    )

    return _filter_for_role(dict(updated._mapping), user.get("role", ""))  # type: ignore[union-attr]


@router.delete("/appointments/{appointment_id}")
def delete_appointment(
    appointment_id: int,
    request: Request,
    user: dict = Depends(require_permission(Permission.APPOINTMENTS_DELETE)),
) -> dict[str, Any]:
    engine = _apt_engine()
    with engine.begin() as conn:
        row = conn.execute(
            select(appointments_table).where(appointments_table.c.id == appointment_id)
        ).first()
        if not row:
            raise HTTPException(status_code=404, detail="Appointment not found")
        conn.execute(appointments_table.delete().where(appointments_table.c.id == appointment_id))

    write_audit(
        user.get("id"), user.get("username"), "appointment_deleted",
        resource=f"appointment:{appointment_id}",
        ip_address=get_client_ip(request),
    )

    return {"deleted": appointment_id}
