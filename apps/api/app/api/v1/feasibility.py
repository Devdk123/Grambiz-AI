"""Feasibility & financial scenario endpoints."""

from fastapi import APIRouter, Depends

from app.core.rate_limit import rate_limit_by_ip
from app.schemas.feasibility import FeasibilityRequest, FeasibilityResponse
from app.services.feasibility import calculate_feasibility

router = APIRouter(prefix="/feasibility", tags=["Feasibility"])


@router.post(
    "/calculate",
    response_model=FeasibilityResponse,
    dependencies=[
        Depends(
            rate_limit_by_ip(
                "feasibility_calc", lambda s: s.rate_limit_feasibility_per_window
            )
        )
    ],
)
def calculate_feasibility_endpoint(
    payload: FeasibilityRequest,
) -> FeasibilityResponse:
    """Evaluate Conservative, Base, and Optimistic financial scenarios from user inputs."""
    return calculate_feasibility(payload)
