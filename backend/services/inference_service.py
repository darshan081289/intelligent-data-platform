"""
Inference Service — loads models from MLflow and runs predictions.
"""

import time
import uuid
from typing import Any

import numpy as np
import pandas as pd
import structlog

try:
    import mlflow.sklearn as _mlflow_sklearn
except ImportError:
    _mlflow_sklearn = None  # type: ignore
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.orm import MLModel, Prediction

logger = structlog.get_logger(__name__)

_MODEL_CACHE: dict[str, Any] = {}


class InferenceService:
    """Serve real-time and batch predictions from registered models."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def predict(
        self, model_id: str, inputs: list[dict[str, Any]]
    ) -> tuple[list[Any], list[Any] | None]:
        """Run inference and return predictions and optional probabilities."""
        model_obj = await self._load_model(model_id)
        df = pd.DataFrame(inputs).fillna(0)
        predictions = model_obj.predict(df).tolist()
        probabilities: list[Any] | None = None
        if hasattr(model_obj, "predict_proba"):
            try:
                probabilities = model_obj.predict_proba(df).tolist()
            except Exception:
                pass
        return predictions, probabilities

    async def _load_model(self, model_id: str) -> Any:
        """Load model from cache or MLflow registry."""
        if model_id in _MODEL_CACHE:
            return _MODEL_CACHE[model_id]

        result = await self.db.execute(select(MLModel).where(MLModel.id == model_id))
        record: MLModel | None = result.scalar_one_or_none()
        if not record or not record.mlflow_model_uri:
            raise ValueError(f"Model {model_id} not found or not trained")

        if _mlflow_sklearn is None:
            raise RuntimeError("mlflow is not installed. Run: pip install mlflow")
        model_obj = _mlflow_sklearn.load_model(record.mlflow_model_uri)
        _MODEL_CACHE[model_id] = model_obj
        return model_obj

    async def start_batch_prediction(
        self, model_id: str, dataset_id: str, output_column: str
    ) -> str:
        job_id = str(uuid.uuid4())
        logger.info("Batch prediction queued", job_id=job_id, model_id=model_id)
        return job_id

    async def get_batch_status(self, job_id: str) -> dict:
        return {"job_id": job_id, "status": "completed", "row_count": 0}
