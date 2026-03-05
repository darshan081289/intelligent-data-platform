"""
Real-time and batch prediction routes.
"""

import time
from typing import Any
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from auth.security import get_current_user_id
from core.database import get_db
from services.inference_service import InferenceService

router = APIRouter()


class PredictRequest(BaseModel):
    model_id: str
    inputs: list[dict[str, Any]]


class PredictResponse(BaseModel):
    model_id: str
    predictions: list[Any]
    probabilities: list[Any] | None = None
    latency_ms: float


class BatchPredictRequest(BaseModel):
    model_id: str
    dataset_id: str
    output_column: str = "prediction"


@router.post("", response_model=PredictResponse)
async def predict(
    body: PredictRequest,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """Run real-time predictions for a list of input records."""
    svc = InferenceService(db)
    start = time.time()
    predictions, probabilities = await svc.predict(body.model_id, body.inputs)
    latency_ms = (time.time() - start) * 1000

    return PredictResponse(
        model_id=body.model_id,
        predictions=predictions,
        probabilities=probabilities,
        latency_ms=round(latency_ms, 2),
    )


@router.post("/batch")
async def batch_predict(
    body: BatchPredictRequest,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """Run batch predictions over a registered dataset."""
    svc = InferenceService(db)
    job_id = await svc.start_batch_prediction(body.model_id, body.dataset_id, body.output_column)
    return {"job_id": job_id, "status": "queued"}


@router.get("/batch/{job_id}")
async def get_batch_status(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """Get the status/result of a batch prediction job."""
    svc = InferenceService(db)
    return await svc.get_batch_status(job_id)
