"""
Forecasting routes — time series predictions.
"""

from typing import Optional
from pydantic import BaseModel
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from auth.security import get_current_user_id
from core.database import get_db
from services.forecasting_service import ForecastingService

router = APIRouter()


class ForecastRequest(BaseModel):
    dataset_id: str
    date_column: str
    target_column: str
    horizon: int = 30
    frequency: str = "D"  # D=daily, W=weekly, M=monthly, Q=quarterly
    model: str = "prophet"  # prophet, arima, sarima, lstm, tft
    include_uncertainty: bool = True
    group_columns: Optional[list[str]] = None


class ForecastPoint(BaseModel):
    ds: str
    yhat: float
    yhat_lower: Optional[float] = None
    yhat_upper: Optional[float] = None


class ForecastResponse(BaseModel):
    forecast_id: str
    model: str
    horizon: int
    frequency: str
    forecast: list[ForecastPoint]
    metrics: Optional[dict] = None


@router.post("", response_model=ForecastResponse)
async def generate_forecast(
    body: ForecastRequest,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """Generate a time-series forecast for the given dataset and target column."""
    svc = ForecastingService(db)
    result = await svc.forecast(body)
    return result


@router.get("/{forecast_id}")
async def get_forecast(
    forecast_id: str,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """Retrieve a previously generated forecast by ID."""
    svc = ForecastingService(db)
    return await svc.get_forecast(forecast_id)
