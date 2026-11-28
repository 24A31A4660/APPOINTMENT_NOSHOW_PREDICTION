"""backend/app/api/simulator.py — Hospital Impact Simulator API."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from backend.app.auth.dependencies import require_permission
from backend.app.auth.permissions import Permission

router = APIRouter(tags=["simulator"])


class SimulatorRequest(BaseModel):
    monthly_appointments: int = Field(1000, ge=1, le=1_000_000)
    noshow_rate: float = Field(0.20, ge=0, le=1)
    cost_per_missed: float = Field(500.0, ge=0)
    reminder_cost: float = Field(0.50, ge=0)
    call_cost: float = Field(10.0, ge=0)
    staff_capacity_pct: float = Field(0.30, ge=0, le=1)
    intervention_effectiveness: float = Field(0.30, ge=0, le=1)


@router.post("/simulator")
def run_simulator(
    req: SimulatorRequest,
    user: dict = Depends(require_permission(Permission.SIMULATOR_RUN)),
) -> dict[str, Any]:
    expected_noshows = req.monthly_appointments * req.noshow_rate
    contactable = expected_noshows * req.staff_capacity_pct
    recovered = contactable * req.intervention_effectiveness
    reminder_cost_total = contactable * req.reminder_cost
    call_cost_total = contactable * 0.3 * req.call_cost
    total_intervention_cost = reminder_cost_total + call_cost_total
    gross_savings = recovered * req.cost_per_missed
    net_savings = gross_savings - total_intervention_cost
    roi = (net_savings / max(total_intervention_cost, 0.01)) * 100 if total_intervention_cost > 0 else 0

    return {
        "inputs": req.model_dump(),
        "monthly": {
            "expected_noshows": round(expected_noshows, 1),
            "contactable_patients": round(contactable, 1),
            "recovered_appointments": round(recovered, 1),
            "intervention_cost": round(total_intervention_cost, 2),
            "gross_savings": round(gross_savings, 2),
            "net_savings": round(net_savings, 2),
            "roi_pct": round(roi, 1),
        },
        "annual": {
            "expected_noshows": round(expected_noshows * 12, 1),
            "recovered_appointments": round(recovered * 12, 1),
            "intervention_cost": round(total_intervention_cost * 12, 2),
            "gross_savings": round(gross_savings * 12, 2),
            "net_savings": round(net_savings * 12, 2),
        },
        "disclaimer": (
            "These are hypothetical scenario estimates based on user-provided assumptions. "
            "Actual outcomes depend on many factors not captured by this model. "
            "Do not present these figures as guaranteed savings."
        ),
    }
