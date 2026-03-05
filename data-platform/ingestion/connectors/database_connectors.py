"""
Database connectors for PostgreSQL, MySQL, MongoDB, Snowflake, BigQuery.
"""

import time
from typing import Any

import pandas as pd
import structlog

from data_platform.ingestion.base_connector import BaseConnector, IngestionConfig

logger = structlog.get_logger(__name__)


class PostgresConnector(BaseConnector):
    """Connector for PostgreSQL using SQLAlchemy + psycopg2."""

    def __init__(self, config: IngestionConfig) -> None:
        super().__init__(config)
        self._engine = None

    def connect(self) -> None:
        from sqlalchemy import create_engine
        dsn = self.config.connection_params["dsn"]  # e.g. postgresql://user:pass@host/db
        self._engine = create_engine(dsn, pool_pre_ping=True)
        logger.info("PostgreSQL connection established")

    def disconnect(self) -> None:
        if self._engine:
            self._engine.dispose()

    def read(self) -> pd.DataFrame:
        query = self.config.connection_params.get("query", "SELECT 1")
        if self.config.incremental and self.config.watermark_column and self.config.watermark_value:
            query = f"{query} WHERE {self.config.watermark_column} > '{self.config.watermark_value}'"
        logger.info("Executing PostgreSQL query", query=query[:200])
        return pd.read_sql(query, self._engine, chunksize=None)

    def get_schema(self) -> dict:
        table = self.config.connection_params.get("table", "")
        df = pd.read_sql(f"SELECT * FROM {table} LIMIT 0", self._engine)
        return {"columns": list(df.columns), "dtypes": df.dtypes.astype(str).to_dict()}


class MySQLConnector(BaseConnector):
    """Connector for MySQL / MariaDB."""

    def __init__(self, config: IngestionConfig) -> None:
        super().__init__(config)
        self._engine = None

    def connect(self) -> None:
        from sqlalchemy import create_engine
        dsn = self.config.connection_params["dsn"]
        self._engine = create_engine(dsn, pool_pre_ping=True)
        logger.info("MySQL connection established")

    def disconnect(self) -> None:
        if self._engine:
            self._engine.dispose()

    def read(self) -> pd.DataFrame:
        query = self.config.connection_params.get("query", "SELECT 1")
        return pd.read_sql(query, self._engine)

    def get_schema(self) -> dict:
        table = self.config.connection_params.get("table", "")
        df = pd.read_sql(f"SELECT * FROM {table} LIMIT 0", self._engine)
        return {"columns": list(df.columns), "dtypes": df.dtypes.astype(str).to_dict()}


class MongoDBConnector(BaseConnector):
    """Connector for MongoDB collections."""

    def __init__(self, config: IngestionConfig) -> None:
        super().__init__(config)
        self._client = None
        self._db = None

    def connect(self) -> None:
        from pymongo import MongoClient
        uri = self.config.connection_params["uri"]
        database = self.config.connection_params["database"]
        self._client = MongoClient(uri)
        self._db = self._client[database]
        logger.info("MongoDB connection established", database=database)

    def disconnect(self) -> None:
        if self._client:
            self._client.close()

    def read(self) -> pd.DataFrame:
        collection_name = self.config.connection_params["collection"]
        filter_query = self.config.connection_params.get("filter", {})
        projection = self.config.connection_params.get("projection", None)
        collection = self._db[collection_name]
        cursor = collection.find(filter_query, projection).batch_size(self.config.batch_size)
        docs = list(cursor)
        df = pd.DataFrame(docs)
        if "_id" in df.columns:
            df["_id"] = df["_id"].astype(str)
        return df

    def get_schema(self) -> dict:
        collection_name = self.config.connection_params["collection"]
        sample = self._db[collection_name].find_one()
        if sample:
            return {"fields": list(sample.keys())}
        return {"fields": []}


class SnowflakeConnector(BaseConnector):
    """Connector for Snowflake data warehouse."""

    def __init__(self, config: IngestionConfig) -> None:
        super().__init__(config)
        self._conn = None

    def connect(self) -> None:
        import snowflake.connector
        params = self.config.connection_params
        self._conn = snowflake.connector.connect(
            account=params["account"],
            user=params["user"],
            password=params["password"],
            database=params["database"],
            schema=params.get("schema", "PUBLIC"),
            warehouse=params.get("warehouse", "COMPUTE_WH"),
        )
        logger.info("Snowflake connection established")

    def disconnect(self) -> None:
        if self._conn:
            self._conn.close()

    def read(self) -> pd.DataFrame:
        query = self.config.connection_params["query"]
        cursor = self._conn.cursor()
        cursor.execute(query)
        cols = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
        return pd.DataFrame(rows, columns=cols)

    def get_schema(self) -> dict:
        query = self.config.connection_params["query"]
        cursor = self._conn.cursor()
        cursor.execute(f"SELECT * FROM ({query}) LIMIT 0")
        return {"columns": [desc[0] for desc in cursor.description]}


class BigQueryConnector(BaseConnector):
    """Connector for Google BigQuery."""

    def __init__(self, config: IngestionConfig) -> None:
        super().__init__(config)
        self._client = None

    def connect(self) -> None:
        from google.cloud import bigquery
        project = self.config.connection_params.get("project")
        self._client = bigquery.Client(project=project)
        logger.info("BigQuery connection established", project=project)

    def disconnect(self) -> None:
        if self._client:
            self._client.close()

    def read(self) -> pd.DataFrame:
        query = self.config.connection_params["query"]
        return self._client.query(query).to_dataframe()

    def get_schema(self) -> dict:
        query = self.config.connection_params["query"]
        job = self._client.query(f"SELECT * FROM ({query}) LIMIT 0")
        schema = job.result().schema
        return {"fields": [{"name": f.name, "type": f.field_type} for f in schema]}
