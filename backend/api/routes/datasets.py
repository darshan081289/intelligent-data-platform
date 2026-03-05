"""
Datasets API routes — upload, list, get, delete, profile.
"""

import io
from typing import Annotated, List, Optional

import pandas as pd
import structlog
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from auth.security import get_current_user_id
from core.database import get_db
from models.orm import Dataset
from services.ingestion_service import IngestionService

logger = structlog.get_logger(__name__)
router = APIRouter()


class DatasetResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    source_type: str
    status: str
    layer: str
    row_count: Optional[int]
    schema_info: Optional[dict]
    stats: Optional[dict]
    storage_path: Optional[str]
    created_at: str

    model_config = {"from_attributes": True}

    def model_post_init(self, __context):
        if hasattr(self, "created_at") and not isinstance(self.created_at, str):
            self.created_at = self.created_at.isoformat()


class DatasetCreateRequest(BaseModel):
    name: str
    description: Optional[str] = None
    source_type: str = "csv"
    tags: List[str] = []


@router.get("", response_model=List[DatasetResponse])
async def list_datasets(
    layer: Optional[str] = Query(None, description="Filter by lakehouse layer (bronze/silver/gold)"),
    status: Optional[str] = Query(None, description="Filter by status"),
    limit: int = Query(50, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """List all datasets with optional filters."""
    query = select(Dataset).order_by(Dataset.created_at.desc()).limit(limit).offset(offset)
    if layer:
        query = query.where(Dataset.layer == layer)
    if status:
        query = query.where(Dataset.status == status)
    result = await db.execute(query)
    datasets = result.scalars().all()
    return [DatasetResponse.model_validate(d) for d in datasets]


@router.post("", response_model=DatasetResponse, status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    file: UploadFile = File(...),
    name: str = Query(...),
    description: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
):
    """Upload a CSV/JSON/Parquet file and register it as a dataset."""
    content = await file.read()
    suffix = file.filename.split(".")[-1].lower() if file.filename else "csv"

    try:
        if suffix == "csv":
            df = pd.read_csv(io.BytesIO(content))
        elif suffix in ("xls", "xlsx"):
            df = pd.read_excel(io.BytesIO(content))
        elif suffix == "json":
            df = pd.read_json(io.BytesIO(content))
        elif suffix == "parquet":
            df = pd.read_parquet(io.BytesIO(content))
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported file type: {suffix}")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse file: {exc}") from exc

    svc = IngestionService(db)
    dataset = await svc.register_dataframe(
        df=df, name=name, description=description, source_type=suffix, owner_id=user_id
    )
    logger.info("Dataset uploaded", dataset_id=dataset.id, rows=dataset.row_count)
    return DatasetResponse.model_validate(dataset)


@router.get("/{dataset_id}", response_model=DatasetResponse)
async def get_dataset(
    dataset_id: str,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """Retrieve a dataset by ID."""
    result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
    dataset = result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    return DatasetResponse.model_validate(dataset)


@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_dataset(
    dataset_id: str,
    db: AsyncSession = Depends(get_db),
    _: Annotated[str, Depends(get_current_user_id)] = None,
):
    """Delete a dataset."""
    result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
    dataset = result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    await db.delete(dataset)
