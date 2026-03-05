"""
Base connector interface for all data ingestion sources.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Iterator

import pandas as pd


@dataclass
class IngestionConfig:
    """Generic ingestion configuration."""
    source_type: str
    connection_params: dict[str, Any] = field(default_factory=dict)
    batch_size: int = 10_000
    incremental: bool = False
    watermark_column: str | None = None
    watermark_value: Any = None
    schema_registry_enabled: bool = True
    validate_schema: bool = True
    retry_attempts: int = 3
    retry_delay_seconds: float = 2.0


@dataclass
class IngestionResult:
    """Result of an ingestion run."""
    source_type: str
    rows_ingested: int
    schema: dict
    storage_path: str
    errors: list[str] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    success: bool = True


class BaseConnector(ABC):
    """Abstract base class for all data source connectors."""

    def __init__(self, config: IngestionConfig) -> None:
        self.config = config

    @abstractmethod
    def connect(self) -> None:
        """Establish connection to the data source."""

    @abstractmethod
    def disconnect(self) -> None:
        """Close the connection."""

    @abstractmethod
    def read(self) -> pd.DataFrame:
        """Read data and return as a DataFrame."""

    def read_in_batches(self) -> Iterator[pd.DataFrame]:
        """Iterator yielding DataFrame batches."""
        df = self.read()
        for start in range(0, len(df), self.config.batch_size):
            yield df.iloc[start : start + self.config.batch_size]

    @abstractmethod
    def get_schema(self) -> dict:
        """Return schema information of the data source."""

    def validate(self, df: pd.DataFrame) -> list[str]:
        """Run basic validation checks; return list of error messages."""
        errors = []
        if df.empty:
            errors.append("DataFrame is empty")
        if df.duplicated().sum() > 0:
            errors.append(f"{df.duplicated().sum()} duplicate rows detected")
        return errors

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, *args):
        self.disconnect()
