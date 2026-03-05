"""
Data platform unit tests — ingestion, transformation, feature store.
"""

import io
import pytest
import pandas as pd
import numpy as np


# ─────────────────────────────────────────────────────────────────────────────
# File Connectors
# ─────────────────────────────────────────────────────────────────────────────

class TestFileConnector:
    def test_csv_read(self, tmp_path):
        from data_platform.ingestion.connectors.file_connectors import FileConnector
        from data_platform.ingestion.base_connector import IngestionConfig

        csv_file = tmp_path / "test.csv"
        csv_file.write_text("name,age,score\nAlice,30,9.5\nBob,25,8.0\nCharlie,35,7.5\n")

        config = IngestionConfig(source_type="csv", connection_params={"path": str(csv_file)})
        connector = FileConnector(config)
        connector.connect()
        df = connector.read()

        assert len(df) == 3
        assert "name" in df.columns
        assert "age" in df.columns

    def test_schema_extraction(self, tmp_path):
        from data_platform.ingestion.connectors.file_connectors import FileConnector
        from data_platform.ingestion.base_connector import IngestionConfig

        csv_file = tmp_path / "schema_test.csv"
        csv_file.write_text("id,value\n1,10.5\n2,20.0\n")

        config = IngestionConfig(source_type="csv", connection_params={"path": str(csv_file)})
        connector = FileConnector(config)
        connector.connect()
        connector.read()
        schema = connector.get_schema()

        assert "columns" in schema
        col_names = [c["name"] for c in schema["columns"]]
        assert "id" in col_names
        assert "value" in col_names

    def test_parquet_read(self, tmp_path):
        from data_platform.ingestion.connectors.file_connectors import FileConnector
        from data_platform.ingestion.base_connector import IngestionConfig

        df_orig = pd.DataFrame({"x": [1, 2, 3], "y": [4.0, 5.0, 6.0]})
        parquet_file = tmp_path / "test.parquet"
        df_orig.to_parquet(parquet_file)

        config = IngestionConfig(source_type="parquet", connection_params={"path": str(parquet_file)})
        connector = FileConnector(config)
        connector.connect()
        df = connector.read()

        assert len(df) == 3
        pd.testing.assert_frame_equal(df, df_orig)


# ─────────────────────────────────────────────────────────────────────────────
# Transformation Pipeline
# ─────────────────────────────────────────────────────────────────────────────

class TestTransformationPipeline:
    def _make_df(self):
        return pd.DataFrame({
            "name": ["  Alice  ", "Bob", "Alice", None],
            "age": [25, None, 25, 40],
            "score": [9.5, 8.0, 9.5, 7.0],
        })

    def test_drop_duplicates(self):
        from data_platform.transformations.transformation_pipeline import drop_duplicates
        df = self._make_df()
        result = drop_duplicates(df)
        assert len(result) <= len(df)

    def test_standardize_strings(self):
        from data_platform.transformations.transformation_pipeline import standardize_strings
        df = pd.DataFrame({"name": ["  ALICE  ", "Bob  "]})
        result = standardize_strings(df)
        assert result["name"].iloc[0] == "alice"
        assert result["name"].iloc[1] == "bob"

    def test_fill_numeric_nulls(self):
        from data_platform.transformations.transformation_pipeline import fill_numeric_nulls
        df = pd.DataFrame({"age": [25.0, None, 40.0], "score": [9.5, 8.0, None]})
        result = fill_numeric_nulls(0.0)(df)
        assert result["age"].isna().sum() == 0
        assert result["score"].isna().sum() == 0

    def test_pipeline_run(self):
        from data_platform.transformations.transformation_pipeline import (
            build_standard_pipeline, drop_duplicates,
        )
        df = self._make_df()
        pipeline = build_standard_pipeline()
        result_df, result = pipeline.run(df)
        assert not result_df.empty
        assert "drop_duplicates" in result.steps_applied
        assert len(result.errors) == 0

    def test_anomaly_detection(self):
        from data_platform.transformations.transformation_pipeline import detect_anomalies_isolation_forest
        np.random.seed(42)
        values = np.random.normal(50, 5, 100).tolist() + [200.0, -100.0]
        df = pd.DataFrame({"value": values})
        result = detect_anomalies_isolation_forest(["value"], contamination=0.05)(df)
        assert "_is_anomaly" in result.columns
        assert result["_is_anomaly"].sum() > 0


# ─────────────────────────────────────────────────────────────────────────────
# Feature Store
# ─────────────────────────────────────────────────────────────────────────────

class TestFeatureStore:
    def test_register_and_get_feature(self):
        """Feature can be registered and retrieved from the in-memory registry."""
        from unittest.mock import patch, MagicMock

        # Patch Redis to avoid a real connection
        with patch("data_platform.feature_store.feature_store._redis_client") as mock_redis:
            from data_platform.feature_store.feature_store import FeatureStore
            store = FeatureStore()
            entry = store.register_feature(
                name="customer_ltv",
                description="Customer lifetime value score",
                entity_key="customer_id",
                feature_type="float",
                source_dataset="customers",
            )
            assert entry["name"] == "customer_ltv"
            assert entry["feature_type"] == "float"

            retrieved = store.get_feature("customer_ltv")
            assert retrieved is not None
            assert retrieved["name"] == "customer_ltv"

    def test_serve_feature_cache_miss(self):
        """Cache miss returns None without raising an exception."""
        from unittest.mock import patch, MagicMock

        with patch("data_platform.feature_store.feature_store._redis_client") as mock_redis:
            mock_redis.get.return_value = None
            from data_platform.feature_store.feature_store import FeatureStore
            store = FeatureStore()
            result = store.serve_feature("nonexistent_feature", "entity_1")
            assert result is None
