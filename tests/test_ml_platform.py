"""
ML Platform unit tests — training pipeline, experiment tracking, drift detection.
"""

import pytest
import numpy as np
import pandas as pd
from unittest.mock import patch, MagicMock
from sklearn.datasets import make_classification, make_regression


# ─────────────────────────────────────────────────────────────────────────────
# AutoML Pipeline
# ─────────────────────────────────────────────────────────────────────────────

class TestAutoMLPipeline:
    @pytest.fixture
    def classification_data(self):
        X, y = make_classification(n_samples=200, n_features=10, random_state=42)
        return pd.DataFrame(X, columns=[f"f{i}" for i in range(10)]), pd.Series(y, name="target")

    @pytest.fixture
    def regression_data(self):
        X, y = make_regression(n_samples=200, n_features=8, noise=0.1, random_state=42)
        return pd.DataFrame(X, columns=[f"f{i}" for i in range(8)]), pd.Series(y, name="target")

    def _make_pipeline(self):
        from ml_platform.training.automl_pipeline import AutoMLPipeline, TrainingConfig
        with patch("ml_platform.experiments.experiment_tracker.mlflow") as mock_mlflow:
            mock_mlflow.set_tracking_uri = MagicMock()
            mock_mlflow.set_experiment = MagicMock()
            from ml_platform.experiments.experiment_tracker import ExperimentTracker
            tracker = ExperimentTracker()
        return AutoMLPipeline(tracker=None)

    def test_classification_training(self, classification_data):
        from ml_platform.training.automl_pipeline import AutoMLPipeline, TrainingConfig
        X, y = classification_data

        with patch("ml_platform.training.automl_pipeline.ExperimentTracker") as MockTracker:
            mock_tracker = MagicMock()
            mock_tracker.start_run.return_value.__enter__ = MagicMock(return_value=mock_tracker)
            mock_tracker.start_run.return_value.__exit__ = MagicMock(return_value=False)
            mock_tracker.log_model.return_value = "runs:/abc/model"
            MockTracker.return_value = mock_tracker

            pipeline = AutoMLPipeline()
            config = TrainingConfig(model_type="classification", framework="sklearn")
            artifacts = pipeline.fit(X, y, config)

        assert artifacts.model is not None
        assert "accuracy" in artifacts.metrics
        assert artifacts.metrics["accuracy"] > 0.5

    def test_regression_training(self, regression_data):
        from ml_platform.training.automl_pipeline import AutoMLPipeline, TrainingConfig
        X, y = regression_data

        with patch("ml_platform.training.automl_pipeline.ExperimentTracker") as MockTracker:
            mock_tracker = MagicMock()
            mock_tracker.start_run.return_value.__enter__ = MagicMock(return_value=mock_tracker)
            mock_tracker.start_run.return_value.__exit__ = MagicMock(return_value=False)
            mock_tracker.log_model.return_value = "runs:/abc/model"
            MockTracker.return_value = mock_tracker

            pipeline = AutoMLPipeline()
            config = TrainingConfig(model_type="regression", framework="sklearn")
            artifacts = pipeline.fit(X, y, config)

        assert artifacts.model is not None
        assert "rmse" in artifacts.metrics
        assert artifacts.metrics["rmse"] >= 0

    def test_feature_importances_extracted(self, classification_data):
        from ml_platform.training.automl_pipeline import AutoMLPipeline, TrainingConfig
        X, y = classification_data

        with patch("ml_platform.training.automl_pipeline.ExperimentTracker") as MockTracker:
            mock_tracker = MagicMock()
            mock_tracker.start_run.return_value.__enter__ = MagicMock(return_value=mock_tracker)
            mock_tracker.start_run.return_value.__exit__ = MagicMock(return_value=False)
            mock_tracker.log_model.return_value = "runs:/abc/model"
            MockTracker.return_value = mock_tracker

            pipeline = AutoMLPipeline()
            config = TrainingConfig(model_type="classification", framework="sklearn")
            artifacts = pipeline.fit(X, y, config)

        assert artifacts.feature_importances is not None
        assert len(artifacts.feature_importances) == 10


# ─────────────────────────────────────────────────────────────────────────────
# Model Monitor (Drift Detection)
# ─────────────────────────────────────────────────────────────────────────────

class TestModelMonitor:
    def _make_reference(self):
        np.random.seed(42)
        return pd.DataFrame({
            "age": np.random.normal(35, 8, 500),
            "income": np.random.normal(60000, 15000, 500),
            "category": np.random.choice(["A", "B", "C"], 500),
        })

    def test_no_drift_same_distribution(self):
        from ml_platform.inference.model_monitor import ModelMonitor
        ref = self._make_reference()
        # Current has same distribution (random seed offset)
        np.random.seed(100)
        current = pd.DataFrame({
            "age": np.random.normal(35, 8, 200),
            "income": np.random.normal(60000, 15000, 200),
            "category": np.random.choice(["A", "B", "C"], 200),
        })
        monitor = ModelMonitor()
        report = monitor.detect_drift(ref, current, model_id="test-model")
        assert report.alert_level in ("ok", "warning")

    def test_drift_detected_shifted_distribution(self):
        from ml_platform.inference.model_monitor import ModelMonitor
        ref = self._make_reference()
        # Strongly shifted current distribution
        np.random.seed(99)
        current = pd.DataFrame({
            "age": np.random.normal(60, 5, 200),      # Mean shifted from 35 → 60
            "income": np.random.normal(20000, 5000, 200),  # Income massively reduced
            "category": np.random.choice(["A", "B", "C"], 200),
        })
        monitor = ModelMonitor()
        report = monitor.detect_drift(ref, current, model_id="shifted-model")
        assert report.overall_drift_detected is True
        assert report.drift_features_count >= 1

    def test_psi_computation(self):
        from ml_platform.inference.model_monitor import ModelMonitor
        np.random.seed(42)
        ref = pd.Series(np.random.normal(0, 1, 1000))
        current = pd.Series(np.random.normal(2, 1, 1000))  # Mean shifted
        monitor = ModelMonitor()
        psi = monitor.compute_psi(ref, current)
        assert psi > 0
        assert isinstance(psi, float)
