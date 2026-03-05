"""
ML Model management routes.
"""

from typing import Optional, List
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from auth.security import get_current_user_id
from core.database import get_db
from models.orm import MLModel

router = APIRouter()


class ModelResponse(BaseModel):
    id: str
    name: str
    version: str
    model_type: str
    framework: str
    status: str
    metrics: Optional[dict]
    hyperparameters: Optional[dict]
    created_at: str
    is_champion: bool

    model_config = {"from_attributes": True}

    def model_post_init(self, __context):
        if hasattr(self, "created_at") and not isinstance(self.created_at, str):
            self.created_at = self.created_at.isoformat()


@router.get("", response_model=List[ModelResponse])
async def list_models(
    model_type: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """List all registered ML models."""
    query = select(MLModel).order_by(MLModel.created_at.desc()).limit(limit)
    if model_type:
        query = query.where(MLModel.model_type == model_type)
    if status:
        query = query.where(MLModel.status == status)
    result = await db.execute(query)
    models = result.scalars().all()
    return [ModelResponse.model_validate(m) for m in models]


@router.get("/{model_id}", response_model=ModelResponse)
async def get_model(
    model_id: str,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """Get a specific model by ID."""
    result = await db.execute(select(MLModel).where(MLModel.id == model_id))
    model = result.scalar_one_or_none()
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    return ModelResponse.model_validate(model)


@router.post("/{model_id}/promote")
async def promote_model(
    model_id: str,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """Promote a model to champion (production) status."""
    result = await db.execute(select(MLModel).where(MLModel.id == model_id))
    model = result.scalar_one_or_none()
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")

    # Demote current champion of same type
    champs = await db.execute(
        select(MLModel).where(MLModel.model_type == model.model_type, MLModel.is_champion == True)
    )
    for champ in champs.scalars().all():
        champ.is_champion = False

    model.is_champion = True
    model.status = "deployed"
    await db.commit()
    return {"model_id": model_id, "status": "promoted to champion"}


@router.delete("/{model_id}", status_code=204)
async def delete_model(
    model_id: str,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """Delete a model registration."""
    result = await db.execute(select(MLModel).where(MLModel.id == model_id))
    model = result.scalar_one_or_none()
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    await db.delete(model)
