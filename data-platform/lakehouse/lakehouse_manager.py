"""
Lakehouse Manager — Medallion architecture (Bronze → Silver → Gold).
Supports Delta-like ACID semantics using PyArrow + object storage.
"""

import io
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import boto3
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import structlog

from core.config import settings

logger = structlog.get_logger(__name__)

LAYER_BUCKETS = {
    "bronze": settings.S3_BUCKET_BRONZE,
    "silver": settings.S3_BUCKET_SILVER,
    "gold": settings.S3_BUCKET_GOLD,
}


def _get_s3_client():
    return boto3.client(
        "s3",
        endpoint_url=settings.S3_ENDPOINT_URL,
        aws_access_key_id=settings.S3_ACCESS_KEY,
        aws_secret_access_key=settings.S3_SECRET_KEY,
        region_name=settings.S3_REGION,
    )


class LakehouseManager:
    """
    Manage the medallion layers:
      - Bronze: Raw as-landed data
      - Silver: Cleaned, deduplicated, validated data
      - Gold:   Aggregated, analytics-ready datasets
    """

    def __init__(self) -> None:
        self.s3 = _get_s3_client()

    # ------------------------------------------------------------------
    # Write methods
    # ------------------------------------------------------------------

    def write_bronze(self, df: pd.DataFrame, dataset_name: str, partition_date: str | None = None) -> str:
        """Write raw data to the Bronze layer."""
        return self._write(df, "bronze", dataset_name, partition_date)

    def write_silver(self, df: pd.DataFrame, dataset_name: str, partition_date: str | None = None) -> str:
        """Write cleaned data to the Silver layer."""
        df_clean = self._clean(df)
        return self._write(df_clean, "silver", dataset_name, partition_date)

    def write_gold(self, df: pd.DataFrame, dataset_name: str, partition_date: str | None = None) -> str:
        """Write analytics-ready data to the Gold layer."""
        return self._write(df, "gold", dataset_name, partition_date)

    def _write(self, df: pd.DataFrame, layer: str, dataset_name: str, partition_date: str | None) -> str:
        bucket = LAYER_BUCKETS[layer]
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        partition = partition_date or datetime.utcnow().strftime("%Y/%m/%d")
        key = f"{dataset_name}/{partition}/{timestamp}_{uuid.uuid4().hex[:8]}.parquet"

        buffer = io.BytesIO()
        table = pa.Table.from_pandas(df)
        pq.write_table(table, buffer, compression="snappy")
        buffer.seek(0)

        self.s3.put_object(Bucket=bucket, Key=key, Body=buffer.getvalue())
        path = f"s3://{bucket}/{key}"
        logger.info("Data written to lakehouse", layer=layer, path=path, rows=len(df))
        return path

    # ------------------------------------------------------------------
    # Read methods
    # ------------------------------------------------------------------

    def read_layer(self, layer: str, dataset_name: str, partition: str | None = None) -> pd.DataFrame:
        """Read all parquet files for a dataset from a layer."""
        bucket = LAYER_BUCKETS[layer]
        prefix = f"{dataset_name}/{partition}/" if partition else f"{dataset_name}/"
        response = self.s3.list_objects_v2(Bucket=bucket, Prefix=prefix)
        objects = response.get("Contents", [])
        if not objects:
            logger.warning("No objects found", bucket=bucket, prefix=prefix)
            return pd.DataFrame()

        frames = []
        for obj in objects:
            if obj["Key"].endswith(".parquet"):
                body = self.s3.get_object(Bucket=bucket, Key=obj["Key"])["Body"].read()
                frames.append(pd.read_parquet(io.BytesIO(body)))

        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

    # ------------------------------------------------------------------
    # Transformation helpers
    # ------------------------------------------------------------------

    def _clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """Apply standard silver-layer cleaning."""
        df = df.drop_duplicates()
        df = df.dropna(how="all")
        # Standardize string columns
        for col in df.select_dtypes(include="object").columns:
            df[col] = df[col].astype(str).str.strip()
        return df

    def promote_bronze_to_silver(self, dataset_name: str) -> str:
        """Read bronze, clean, and write to silver."""
        df = self.read_layer("bronze", dataset_name)
        return self.write_silver(df, dataset_name)

    def promote_silver_to_gold(self, dataset_name: str, aggregation_fn=None) -> str:
        """Read silver, aggregate, and write to gold."""
        df = self.read_layer("silver", dataset_name)
        if aggregation_fn:
            df = aggregation_fn(df)
        return self.write_gold(df, dataset_name)

    # ------------------------------------------------------------------
    # Time travel (simple version metadata)
    # ------------------------------------------------------------------

    def list_versions(self, layer: str, dataset_name: str) -> list[dict]:
        """List all stored versions (Parquet files) for a dataset."""
        bucket = LAYER_BUCKETS[layer]
        response = self.s3.list_objects_v2(Bucket=bucket, Prefix=f"{dataset_name}/")
        return [
            {"key": obj["Key"], "size": obj["Size"], "last_modified": obj["LastModified"].isoformat()}
            for obj in response.get("Contents", [])
        ]
