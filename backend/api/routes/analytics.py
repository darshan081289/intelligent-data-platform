"""
Analytics routes — aggregations, KPIs, cohort analysis, NL queries.
"""

from typing import Optional
from pydantic import BaseModel
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from auth.security import get_current_user_id
from core.database import get_db
from services.analytics_service import AnalyticsService

router = APIRouter()


class KPIResponse(BaseModel):
    kpi_name: str
    value: float
    unit: Optional[str]
    change_pct: Optional[float]
    trend: Optional[list[dict]]


class NLQueryRequest(BaseModel):
    question: str
    dataset_id: Optional[str] = None


class NLQueryResponse(BaseModel):
    question: str
    sql: Optional[str]
    answer: str
    data: Optional[list[dict]]


@router.get("/kpis")
async def get_kpis(
    dataset_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """Return key performance indicators for the platform or a specific dataset."""
    svc = AnalyticsService(db)
    return await svc.compute_kpis(dataset_id)


@router.get("/cohort")
async def cohort_analysis(
    dataset_id: str,
    date_column: str,
    metric_column: str,
    group_column: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """Run cohort analysis on a dataset."""
    svc = AnalyticsService(db)
    return await svc.cohort_analysis(dataset_id, date_column, metric_column, group_column)


@router.post("/nl-query", response_model=NLQueryResponse)
async def natural_language_query(
    body: NLQueryRequest,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """Answer a natural language analytics question using LLM-generated SQL."""
    svc = AnalyticsService(db)
    return await svc.natural_language_query(body.question, body.dataset_id)


@router.get("/summary")
async def platform_summary(
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """Return a high-level platform summary: datasets, models, pipelines, predictions."""
    svc = AnalyticsService(db)
    return await svc.platform_summary()
