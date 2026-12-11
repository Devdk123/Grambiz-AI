"""Feasibility & financial scenario endpoints."""

from fastapi import APIRouter

from app.schemas.feasibility import FeasibilityRequest, FeasibilityResponse
from app.services.feasibility import calculate_feasibility

router = APIRouter(prefix="/feasibility", tags=["Feasibility"])


@router.post("/calculate", response_model=FeasibilityResponse)
def calculate_feasibility_endpoint(
    payload: FeasibilityRequest,
) -> FeasibilityResponse:
    """Evaluate Conservative, Base, and Optimistic financial scenarios from user inputs."""
    return calculate_feasibility(payload)
