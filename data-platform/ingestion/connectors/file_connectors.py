"""
File connectors: CSV, Excel, JSON, XML, Parquet with validation and schema detection.
"""

import io
from pathlib import Path
from typing import Union

import pandas as pd
import structlog

from data_platform.ingestion.base_connector import BaseConnector, IngestionConfig

logger = structlog.get_logger(__name__)


class FileConnector(BaseConnector):
    """Unified connector for file-based data sources."""

    SUPPORTED_FORMATS = {"csv", "xls", "xlsx", "json", "xml", "parquet", "feather", "orc"}

    def __init__(self, config: IngestionConfig) -> None:
        super().__init__(config)
        self._data: pd.DataFrame | None = None

    def connect(self) -> None:
        file_path: str = self.config.connection_params["path"]
        suffix = Path(file_path).suffix.lstrip(".").lower()
        if suffix not in self.SUPPORTED_FORMATS:
            raise ValueError(f"Unsupported file format: {suffix}")
        logger.info("FileConnector ready", path=file_path, format=suffix)

    def disconnect(self) -> None:
        self._data = None

    def read(self) -> pd.DataFrame:
        params = self.config.connection_params
        file_path: Union[str, bytes] = params["path"]
        suffix = Path(str(file_path)).suffix.lstrip(".").lower()

        reader_kwargs = params.get("reader_kwargs", {})
        if suffix == "csv":
            df = pd.read_csv(file_path, **reader_kwargs)
        elif suffix in ("xls", "xlsx"):
            df = pd.read_excel(file_path, **reader_kwargs)
        elif suffix == "json":
            df = pd.read_json(file_path, **reader_kwargs)
        elif suffix == "xml":
            df = pd.read_xml(file_path, **reader_kwargs)
        elif suffix == "parquet":
            df = pd.read_parquet(file_path, **reader_kwargs)
        elif suffix == "feather":
            df = pd.read_feather(file_path, **reader_kwargs)
        elif suffix == "orc":
            df = pd.read_orc(file_path, **reader_kwargs)
        else:
            raise ValueError(f"Unsupported format: {suffix}")

        self._data = df
        logger.info("File read", rows=len(df), cols=len(df.columns), path=file_path)
        return df

    def get_schema(self) -> dict:
        if self._data is None:
            self.read()
        df = self._data
        return {
            "columns": [
                {
                    "name": col,
                    "dtype": str(dtype),
                    "nullable": bool(df[col].isnull().any()),
                    "unique_count": int(df[col].nunique()),
                    "sample": df[col].dropna().head(3).tolist(),
                }
                for col, dtype in df.dtypes.items()
            ],
            "shape": list(df.shape),
        }

    def validate(self, df: pd.DataFrame) -> list[str]:
        errors = super().validate(df)
        null_pct = df.isnull().mean()
        high_null_cols = null_pct[null_pct > 0.9].index.tolist()
        if high_null_cols:
            errors.append(f"Columns with >90% nulls: {high_null_cols}")
        return errors
