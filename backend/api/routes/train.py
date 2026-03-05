"""
Model training routes.
"""

from typing import Optional
from pydantic import BaseModel
from fastapi import APIRouter, Depends, BackgroundTasks, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from auth.security import get_current_user_id
from core.database import get_db
from services.training_service import TrainingService

router = APIRouter()


class TrainRequest(BaseModel):
    dataset_id: str
    model_name: str
    model_type: str  # classification, regression, clustering, anomaly_detection
    framework: str = "sklearn"  # sklearn, xgboost, lightgbm, pytorch
    target_column: Optional[str] = None
    feature_columns: Optional[list[str]] = None
    hyperparameters: dict = {}
    test_size: float = 0.2
    cv_folds: int = 5


class TrainResponse(BaseModel):
    run_id: str
    model_id: str
    status: str
    message: str


@router.post("", response_model=TrainResponse)
async def start_training(
    body: TrainRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
):
    """Start a model training job asynchronously."""
    svc = TrainingService(db)
    model_id, run_id = await svc.create_training_job(body)
    background_tasks.add_task(svc.run_training, model_id, body)
    return TrainResponse(
        run_id=run_id,
        model_id=model_id,
        status="queued",
        message="Training job started successfully",
    )


@router.get("/{run_id}/status")
async def get_training_status(
    run_id: str,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """Get the status of a training run."""
    svc = TrainingService(db)
    return await svc.get_run_status(run_id)
