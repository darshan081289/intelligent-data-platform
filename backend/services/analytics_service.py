"""
Analytics Service — KPI computation, cohort analysis, NL-to-SQL queries.
"""

from typing import Any, Optional

import pandas as pd
import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.orm import Dataset, MLModel, Pipeline, Prediction

logger = structlog.get_logger(__name__)


class AnalyticsService:
    """Compute KPIs, cohort analytics, and run natural language queries."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def compute_kpis(self, dataset_id: Optional[str] = None) -> list[dict]:
        """Return platform-level KPIs."""
        dataset_count = (await self.db.execute(select(func.count(Dataset.id)))).scalar()
        model_count = (await self.db.execute(select(func.count(MLModel.id)))).scalar()
        prediction_count = (await self.db.execute(select(func.count(Prediction.id)))).scalar()

        return [
            {"kpi_name": "Total Datasets", "value": dataset_count, "unit": "datasets", "change_pct": None},
            {"kpi_name": "Trained Models", "value": model_count, "unit": "models", "change_pct": None},
            {"kpi_name": "Total Predictions", "value": prediction_count, "unit": "predictions", "change_pct": None},
        ]

    async def cohort_analysis(
        self,
        dataset_id: str,
        date_column: str,
        metric_column: str,
        group_column: Optional[str] = None,
    ) -> dict:
        """Perform cohort retention/metric analysis."""
        result = await self.db.execute(select(Dataset).where(Dataset.id == dataset_id))
        dataset = result.scalar_one_or_none()
        if not dataset or not dataset.storage_path:
            return {"error": f"Dataset {dataset_id} not found"}

        try:
            df = pd.read_parquet(dataset.storage_path)
            df[date_column] = pd.to_datetime(df[date_column])
            df["cohort_month"] = df[date_column].dt.to_period("M").astype(str)

            if group_column and group_column in df.columns:
                cohort_data = (
                    df.groupby(["cohort_month", group_column])[metric_column]
                    .agg(["mean", "sum", "count"])
                    .reset_index()
                    .to_dict(orient="records")
                )
            else:
                cohort_data = (
                    df.groupby("cohort_month")[metric_column]
                    .agg(["mean", "sum", "count"])
                    .reset_index()
                    .to_dict(orient="records")
                )
            return {"cohort_data": cohort_data, "dataset_id": dataset_id}
        except Exception as exc:
            logger.error("Cohort analysis failed", error=str(exc))
            return {"error": str(exc)}

    async def natural_language_query(self, question: str, dataset_id: Optional[str]) -> dict:
        """Use LLM to translate a natural language question to SQL/answer."""
        try:
            from langchain_openai import ChatOpenAI
            from langchain.prompts import PromptTemplate
            from core.config import settings

            llm = ChatOpenAI(model=settings.LLM_MODEL, temperature=0, openai_api_key=settings.OPENAI_API_KEY)
            prompt = PromptTemplate.from_template(
                "You are a data analyst. Answer the following question concisely: {question}"
            )
            chain = prompt | llm
            answer = chain.invoke({"question": question})
            return {"question": question, "sql": None, "answer": answer.content, "data": None}
        except Exception as exc:
            logger.warning("NL query fallback", error=str(exc))
            return {
                "question": question,
                "sql": None,
                "answer": f"[LLM unavailable] Please configure OPENAI_API_KEY. Question received: {question}",
                "data": None,
            }

    async def platform_summary(self) -> dict:
        """Return high-level platform summary counts."""
        return {
            "datasets": (await self.db.execute(select(func.count(Dataset.id)))).scalar(),
            "models": (await self.db.execute(select(func.count(MLModel.id)))).scalar(),
            "pipelines": (await self.db.execute(select(func.count(Pipeline.id)))).scalar(),
            "predictions": (await self.db.execute(select(func.count(Prediction.id)))).scalar(),
        }
