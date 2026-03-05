"""
Data Transformation Pipeline — batch ETL processing with validation, deduplication,
enrichment, and anomaly detection using pandas and optionally PySpark.
"""

from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np
import pandas as pd
import structlog

logger = structlog.get_logger(__name__)


@dataclass
class TransformationStep:
    """A single named transformation step."""
    name: str
    fn: Callable[[pd.DataFrame], pd.DataFrame]
    description: str = ""


@dataclass
class TransformationResult:
    rows_in: int
    rows_out: int
    steps_applied: list[str]
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    duration_seconds: float = 0.0


class TransformationPipeline:
    """
    Composable, logged ETL transformation pipeline.

    Steps can be registered and will be applied sequentially.
    Each step logs its input/output shapes for observability.
    """

    def __init__(self, name: str) -> None:
        self.name = name
        self._steps: list[TransformationStep] = []

    def add_step(self, name: str, fn: Callable[[pd.DataFrame], pd.DataFrame], description: str = "") -> "TransformationPipeline":
        """Register a transformation step."""
        self._steps.append(TransformationStep(name=name, fn=fn, description=description))
        return self

    def run(self, df: pd.DataFrame) -> tuple[pd.DataFrame, TransformationResult]:
        """Execute all transformation steps in sequence."""
        import time
        start = time.time()
        rows_in = len(df)
        applied: list[str] = []
        errors: list[str] = []
        warnings: list[str] = []

        for step in self._steps:
            try:
                before = len(df)
                df = step.fn(df)
                after = len(df)
                logger.info("Transformation step applied", step=step.name, rows_before=before, rows_after=after)
                applied.append(step.name)
                if after < before * 0.5:
                    warnings.append(f"Step '{step.name}' removed >{50}% of rows")
            except Exception as exc:
                logger.error("Transformation step failed", step=step.name, error=str(exc))
                errors.append(f"{step.name}: {exc}")

        result = TransformationResult(
            rows_in=rows_in,
            rows_out=len(df),
            steps_applied=applied,
            errors=errors,
            warnings=warnings,
            duration_seconds=round(time.time() - start, 3),
        )
        return df, result


# ---------------------------------------------------------------------------
# Built-in transformation functions
# ---------------------------------------------------------------------------

def drop_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    return df.drop_duplicates()


def drop_all_null_rows(df: pd.DataFrame) -> pd.DataFrame:
    return df.dropna(how="all")


def fill_numeric_nulls(fill_value: float = 0.0) -> Callable[[pd.DataFrame], pd.DataFrame]:
    def _fn(df: pd.DataFrame) -> pd.DataFrame:
        num_cols = df.select_dtypes(include="number").columns
        df[num_cols] = df[num_cols].fillna(fill_value)
        return df
    return _fn


def standardize_strings(df: pd.DataFrame) -> pd.DataFrame:
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].astype(str).str.strip().str.lower()
    return df


def remove_outliers_iqr(columns: list[str], factor: float = 1.5) -> Callable[[pd.DataFrame], pd.DataFrame]:
    def _fn(df: pd.DataFrame) -> pd.DataFrame:
        for col in columns:
            if col not in df.columns:
                continue
            q1 = df[col].quantile(0.25)
            q3 = df[col].quantile(0.75)
            iqr = q3 - q1
            df = df[(df[col] >= q1 - factor * iqr) & (df[col] <= q3 + factor * iqr)]
        return df
    return _fn


def detect_anomalies_isolation_forest(
    columns: list[str],
    contamination: float = 0.05,
) -> Callable[[pd.DataFrame], pd.DataFrame]:
    def _fn(df: pd.DataFrame) -> pd.DataFrame:
        from sklearn.ensemble import IsolationForest
        available = [c for c in columns if c in df.columns]
        if not available:
            return df
        X = df[available].fillna(0)
        clf = IsolationForest(contamination=contamination, random_state=42)
        df["_anomaly_score"] = clf.fit_predict(X)
        df["_is_anomaly"] = df["_anomaly_score"] == -1
        logger.info("Anomaly detection complete", anomalies=int(df["_is_anomaly"].sum()))
        return df
    return _fn


def enrich_with_date_parts(date_column: str) -> Callable[[pd.DataFrame], pd.DataFrame]:
    def _fn(df: pd.DataFrame) -> pd.DataFrame:
        df[date_column] = pd.to_datetime(df[date_column], errors="coerce")
        df[f"{date_column}_year"] = df[date_column].dt.year
        df[f"{date_column}_month"] = df[date_column].dt.month
        df[f"{date_column}_dayofweek"] = df[date_column].dt.dayofweek
        df[f"{date_column}_quarter"] = df[date_column].dt.quarter
        return df
    return _fn


def build_standard_pipeline(date_columns: list[str] | None = None) -> TransformationPipeline:
    """Build and return a standard transformation pipeline."""
    pipeline = (
        TransformationPipeline("standard")
        .add_step("drop_duplicates", drop_duplicates, "Remove duplicate rows")
        .add_step("drop_all_null_rows", drop_all_null_rows, "Remove fully null rows")
        .add_step("standardize_strings", standardize_strings, "Trim and lowercase strings")
        .add_step("fill_numeric_nulls", fill_numeric_nulls(0.0), "Fill numeric nulls with 0")
    )
    if date_columns:
        for col in date_columns:
            pipeline.add_step(f"enrich_{col}", enrich_with_date_parts(col), f"Enrich {col} with date parts")
    return pipeline
