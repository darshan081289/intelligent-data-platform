"""
Pipeline Service — orchestrates pipeline run creation and execution.
"""

import uuid
from datetime import datetime
from typing import Any

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.orm import Pipeline, PipelineRun

logger = structlog.get_logger(__name__)


class PipelineService:
    """Manage pipeline run lifecycle."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create_run(self, pipeline_id: str) -> str:
        run_id = str(uuid.uuid4())
        run = PipelineRun(id=run_id, pipeline_id=pipeline_id, status="running")
        self.db.add(run)
        await self.db.commit()
        return run_id

    async def execute_run(self, run_id: str, pipeline: Pipeline) -> None:
        """Execute the pipeline logic (background task)."""
        logger.info("Executing pipeline", run_id=run_id, pipeline_id=pipeline.id, type=pipeline.pipeline_type)
        try:
            if pipeline.pipeline_type == "ingestion":
                await self._run_ingestion(pipeline.config or {})
            elif pipeline.pipeline_type == "transformation":
                await self._run_transformation(pipeline.config or {})
            elif pipeline.pipeline_type == "training":
                await self._run_training(pipeline.config or {})
            await self._complete_run(run_id, metrics={"status": "ok"})
        except Exception as exc:
            logger.error("Pipeline run failed", run_id=run_id, error=str(exc))
            await self._fail_run(run_id, str(exc))

    async def _run_ingestion(self, config: dict) -> None:
        logger.info("Running ingestion pipeline", config=config)

    async def _run_transformation(self, config: dict) -> None:
        logger.info("Running transformation pipeline", config=config)

    async def _run_training(self, config: dict) -> None:
        logger.info("Running training pipeline", config=config)

    async def _complete_run(self, run_id: str, metrics: dict) -> None:
        result = await self.db.execute(select(PipelineRun).where(PipelineRun.id == run_id))
        run = result.scalar_one_or_none()
        if run:
            run.status = "success"
            run.completed_at = datetime.utcnow()
            run.metrics = metrics
            await self.db.commit()

    async def _fail_run(self, run_id: str, error: str) -> None:
        result = await self.db.execute(select(PipelineRun).where(PipelineRun.id == run_id))
        run = result.scalar_one_or_none()
        if run:
            run.status = "failed"
            run.completed_at = datetime.utcnow()
            run.error_message = error
            await self.db.commit()
