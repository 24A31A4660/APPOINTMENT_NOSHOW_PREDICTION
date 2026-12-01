"""backend/app/api/interventions.py — Smart Intervention Planner API."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from backend.app.auth.dependencies import require_permission
from backend.app.auth.permissions import Permission

logger = logging.getLogger(__name__)
router = APIRouter(tags=["interventions"])


class AppointmentRisk(BaseModel):
    appointment_id: str
    patient_id: str
    prob_noshow: float = Field(..., ge=0, le=1)
    risk_category: str


class InterventionPlanRequest(BaseModel):
    appointments: list[AppointmentRisk] = Field(..., max_length=10_000)
    daily_capacity: int = Field(50, ge=1, le=10000)
    reminder_cost: float = Field(0.5, ge=0)
    call_cost: float = Field(10.0, ge=0)
    intervention_effectiveness: float = Field(0.3, ge=0, le=1)


@router.post("/interventions/plan")
def plan_interventions(
    req: InterventionPlanRequest,
    user: dict = Depends(require_permission(Permission.INTERVENTIONS_PLAN)),
) -> dict[str, Any]:
    appointments = sorted(req.appointments, key=lambda a: a.prob_noshow, reverse=True)

    queue = []
    total_cost = 0.0
    capacity_used = 0

    for apt in appointments:
        if capacity_used >= req.daily_capacity:
            break
        if apt.prob_noshow >= 0.65:
            action = "Follow-up call"
            cost = req.call_cost
        elif apt.prob_noshow >= 0.40:
            action = "Confirmation request"
            cost = (req.reminder_cost + req.call_cost) / 2
        elif apt.prob_noshow >= 0.20:
            action = "SMS reminder"
            cost = req.reminder_cost
        else:
            action = "No action"
            cost = 0.0

        if action != "No action":
            queue.append({
                "appointment_id": apt.appointment_id,
                "patient_id": apt.patient_id,
                "risk_category": apt.risk_category,
                "prob_noshow": round(apt.prob_noshow, 4),
                "recommended_action": action,
                "estimated_cost": cost,
            })
            total_cost += cost
            capacity_used += 1

    high_risk = [a for a in appointments if a.prob_noshow >= 0.65]
    planned_ids = {q["appointment_id"] for q in queue}
    expected_noshows_without = sum(a.prob_noshow for a in appointments)
    expected_noshows_with = sum(
        a.prob_noshow * (1 - req.intervention_effectiveness)
        if a.appointment_id in planned_ids
        else a.prob_noshow
        for a in appointments
    )
    recovered = max(0, expected_noshows_without - expected_noshows_with)

    return {
        "intervention_queue": queue,
        "summary": {
            "total_appointments": len(appointments),
            "interventions_planned": len(queue),
            "capacity_used": capacity_used,
            "daily_capacity": req.daily_capacity,
            "total_estimated_cost": round(total_cost, 2),
            "high_risk_appointments": len(high_risk),
            "expected_noshows_without_intervention": round(expected_noshows_without, 1),
            "expected_noshows_with_intervention": round(expected_noshows_with, 1),
            "estimated_recovered_appointments": round(recovered, 1),
        },
        "disclaimer": (
            "This is a prioritization tool only. Never cancel or deny appointments "
            "based on predicted risk. Human clinical judgment must be applied."
        ),
    }
