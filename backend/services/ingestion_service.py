"""
Ingestion Service — registers DataFrames, computes schema, stores to lakehouse.
"""

import json
import uuid
from datetime import datetime

import pandas as pd
import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from models.orm import Dataset

logger = structlog.get_logger(__name__)


class IngestionService:
    """Handle data ingestion, schema detection, and dataset registration."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def register_dataframe(
        self,
        df: pd.DataFrame,
        name: str,
        description: str | None,
        source_type: str,
        owner_id: str | None = None,
    ) -> Dataset:
        """Register a Pandas DataFrame as a platform dataset."""
        schema_info = self._extract_schema(df)
        stats = self._compute_stats(df)

        dataset = Dataset(
            id=str(uuid.uuid4()),
            name=name,
            description=description,
            source_type=source_type,
            status="ready",
            schema_info=schema_info,
            stats=stats,
            row_count=len(df),
            layer="bronze",
            owner_id=owner_id,
        )
        self.db.add(dataset)
        await self.db.commit()
        await self.db.refresh(dataset)
        logger.info("Dataset registered", dataset_id=dataset.id, rows=dataset.row_count)
        return dataset

    def _extract_schema(self, df: pd.DataFrame) -> dict:
        """Extract column names and dtypes from a DataFrame."""
        return {
            "columns": [
                {"name": col, "dtype": str(dtype), "nullable": df[col].isnull().any()}
                for col, dtype in df.dtypes.items()
            ],
            "shape": list(df.shape),
        }

    def _compute_stats(self, df: pd.DataFrame) -> dict:
        """Compute basic descriptive statistics."""
        numeric_cols = df.select_dtypes(include="number")
        stats: dict = {
            "row_count": len(df),
            "column_count": len(df.columns),
            "missing_values": df.isnull().sum().to_dict(),
            "duplicate_rows": int(df.duplicated().sum()),
        }
        if not numeric_cols.empty:
            desc = numeric_cols.describe().to_dict()
            stats["numeric_summary"] = {
                col: {k: round(v, 4) for k, v in vals.items()}
                for col, vals in desc.items()
            }
        return stats
