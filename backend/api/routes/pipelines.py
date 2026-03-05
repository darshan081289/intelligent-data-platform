"""
Pipeline management routes.
"""

from typing import Optional, List
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from auth.security import get_current_user_id
from core.database import get_db
from models.orm import Pipeline, PipelineRun
from services.pipeline_service import PipelineService

router = APIRouter()


class PipelineResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    pipeline_type: str
    status: str
    schedule_cron: Optional[str]
    created_at: str
    model_config = {"from_attributes": True}

    def model_post_init(self, __context):
        if hasattr(self, "created_at") and not isinstance(self.created_at, str):
            self.created_at = self.created_at.isoformat()


class PipelineCreateRequest(BaseModel):
    name: str
    description: Optional[str] = None
    pipeline_type: str  # ingestion, transformation, training, inference
    config: dict = {}
    schedule_cron: Optional[str] = None


@router.get("", response_model=List[PipelineResponse])
async def list_pipelines(
    pipeline_type: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    query = select(Pipeline).order_by(Pipeline.created_at.desc())
    if pipeline_type:
        query = query.where(Pipeline.pipeline_type == pipeline_type)
    result = await db.execute(query)
    return [PipelineResponse.model_validate(p) for p in result.scalars().all()]


@router.post("", response_model=PipelineResponse, status_code=201)
async def create_pipeline(
    body: PipelineCreateRequest,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    pipeline = Pipeline(
        name=body.name,
        description=body.description,
        pipeline_type=body.pipeline_type,
        config=body.config,
        schedule_cron=body.schedule_cron,
    )
    db.add(pipeline)
    await db.commit()
    await db.refresh(pipeline)
    return PipelineResponse.model_validate(pipeline)


@router.post("/{pipeline_id}/run")
async def run_pipeline(
    pipeline_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """Trigger a pipeline run asynchronously."""
    result = await db.execute(select(Pipeline).where(Pipeline.id == pipeline_id))
    pipeline = result.scalar_one_or_none()
    if not pipeline:
        raise HTTPException(status_code=404, detail="Pipeline not found")

    svc = PipelineService(db)
    run_id = await svc.create_run(pipeline_id)
    background_tasks.add_task(svc.execute_run, run_id, pipeline)
    return {"run_id": run_id, "status": "triggered"}


@router.get("/{pipeline_id}/runs")
async def get_pipeline_runs(
    pipeline_id: str,
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    result = await db.execute(
        select(PipelineRun)
        .where(PipelineRun.pipeline_id == pipeline_id)
        .order_by(PipelineRun.started_at.desc())
        .limit(limit)
    )
    runs = result.scalars().all()
    return [
        {
            "id": r.id,
            "status": r.status,
            "started_at": r.started_at.isoformat() if r.started_at else None,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
            "metrics": r.metrics,
        }
        for r in runs
    ]
