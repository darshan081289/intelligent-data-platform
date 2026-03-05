"""
Decision Intelligence Engine routes.
"""

from typing import Optional
from pydantic import BaseModel
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from auth.security import get_current_user_id
from core.database import get_db
from services.decision_service import DecisionService

router = APIRouter()


class DecisionRequest(BaseModel):
    context: dict  # e.g. {"customer_id": "C123", "segment": "premium", "churn_prob": 0.82}
    domain: str = "general"  # marketing, inventory, pricing, retention, fraud
    max_actions: int = 3
    business_rules: Optional[list[dict]] = None


class Action(BaseModel):
    action: str
    rationale: str
    confidence: float
    expected_impact: Optional[str] = None
    priority: int


class DecisionResponse(BaseModel):
    decision_id: str
    context: dict
    recommended_actions: list[Action]
    supporting_predictions: Optional[dict] = None


@router.post("", response_model=DecisionResponse)
async def get_decision(
    body: DecisionRequest,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """Generate AI-driven decision recommendations based on context and predictions."""
    svc = DecisionService(db)
    return await svc.generate_decision(body)


@router.get("/history")
async def decision_history(
    limit: int = 20,
    domain: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """Retrieve the history of past decision recommendations."""
    svc = DecisionService(db)
    return await svc.get_history(limit=limit, domain=domain)
