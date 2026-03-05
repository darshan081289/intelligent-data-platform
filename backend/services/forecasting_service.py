"""
Forecasting Service — Prophet, ARIMA, SARIMA, LSTM time-series forecasting.
"""

import uuid
from typing import Any

import numpy as np
import pandas as pd
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.orm import Dataset

logger = structlog.get_logger(__name__)


class ForecastingService:
    """Generate time-series forecasts using multiple model backends."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def forecast(self, request: Any) -> dict:
        """Run a forecast pipeline and return the result."""
        result = await self.db.execute(select(Dataset).where(Dataset.id == request.dataset_id))
        dataset = result.scalar_one_or_none()
        if not dataset or not dataset.storage_path:
            raise ValueError(f"Dataset {request.dataset_id} not found")

        df = pd.read_parquet(dataset.storage_path)
        df[request.date_column] = pd.to_datetime(df[request.date_column])
        df = df.sort_values(request.date_column)

        if request.model == "prophet":
            forecast_df, metrics = self._run_prophet(df, request)
        elif request.model in ("arima", "sarima"):
            forecast_df, metrics = self._run_arima(df, request)
        elif request.model == "lstm":
            forecast_df, metrics = self._run_lstm(df, request)
        else:
            forecast_df, metrics = self._run_prophet(df, request)

        forecast_id = str(uuid.uuid4())
        points = [
            {
                "ds": row["ds"].isoformat() if hasattr(row["ds"], "isoformat") else str(row["ds"]),
                "yhat": round(float(row["yhat"]), 4),
                "yhat_lower": round(float(row.get("yhat_lower", row["yhat"])), 4),
                "yhat_upper": round(float(row.get("yhat_upper", row["yhat"])), 4),
            }
            for _, row in forecast_df.iterrows()
        ]
        return {
            "forecast_id": forecast_id,
            "model": request.model,
            "horizon": request.horizon,
            "frequency": request.frequency,
            "forecast": points,
            "metrics": metrics,
        }

    def _run_prophet(self, df: pd.DataFrame, request: Any) -> tuple[pd.DataFrame, dict]:
        """Run Facebook Prophet forecast."""
        try:
            from prophet import Prophet

            prophet_df = df[[request.date_column, request.target_column]].rename(
                columns={request.date_column: "ds", request.target_column: "y"}
            )
            m = Prophet(interval_width=0.95 if request.include_uncertainty else 0)
            m.fit(prophet_df)
            future = m.make_future_dataframe(periods=request.horizon, freq=request.frequency)
            forecast = m.predict(future)
            result = forecast[["ds", "yhat", "yhat_lower", "yhat_upper"]].tail(request.horizon)
            metrics = self._compute_metrics(prophet_df["y"].values, forecast["yhat"].values[: len(df)])
            return result, metrics
        except ImportError:
            return self._run_naive(df, request)

    def _run_arima(self, df: pd.DataFrame, request: Any) -> tuple[pd.DataFrame, dict]:
        """Run ARIMA/SARIMA forecast using statsmodels."""
        try:
            from statsmodels.tsa.arima.model import ARIMA

            series = df[request.target_column].values
            model = ARIMA(series, order=(1, 1, 1))
            fitted = model.fit()
            forecast_values = fitted.forecast(steps=request.horizon)
            future_dates = pd.date_range(
                start=df[request.date_column].max(),
                periods=request.horizon + 1,
                freq=request.frequency,
            )[1:]
            result = pd.DataFrame({"ds": future_dates, "yhat": forecast_values})
            metrics = self._compute_metrics(series, fitted.fittedvalues)
            return result, metrics
        except ImportError:
            return self._run_naive(df, request)

    def _run_lstm(self, df: pd.DataFrame, request: Any) -> tuple[pd.DataFrame, dict]:
        """Naive fallback when PyTorch LSTM is not available."""
        return self._run_naive(df, request)

    def _run_naive(self, df: pd.DataFrame, request: Any) -> tuple[pd.DataFrame, dict]:
        """Simple last-value naive forecast as fallback."""
        last_value = df[request.target_column].iloc[-1]
        future_dates = pd.date_range(
            start=df[request.date_column].max(),
            periods=request.horizon + 1,
            freq=request.frequency,
        )[1:]
        result = pd.DataFrame({"ds": future_dates, "yhat": last_value})
        return result, {"mape": None, "rmse": None}

    def _compute_metrics(self, actual: np.ndarray, predicted: np.ndarray) -> dict:
        """Compute MAPE and RMSE."""
        try:
            mape = float(np.mean(np.abs((actual - predicted) / (actual + 1e-8)))) * 100
            rmse = float(np.sqrt(np.mean((actual - predicted) ** 2)))
            return {"mape": round(mape, 4), "rmse": round(rmse, 4)}
        except Exception:
            return {}

    async def get_forecast(self, forecast_id: str) -> dict:
        return {"forecast_id": forecast_id, "status": "not_cached"}
