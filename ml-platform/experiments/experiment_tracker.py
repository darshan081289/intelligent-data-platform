"""
Experiment Tracker — wraps MLflow for experiment tracking, parameter logging,
metric logging and artifact management.
"""

from contextlib import contextmanager
from typing import Any, Iterator

import mlflow
import structlog

from core.config import settings

logger = structlog.get_logger(__name__)


class ExperimentTracker:
    """
    Thin wrapper around MLflow to track experiments, runs, parameters,
    metrics and artifacts in a consistent way.
    """

    def __init__(self, experiment_name: str | None = None) -> None:
        mlflow.set_tracking_uri(settings.MLFLOW_TRACKING_URI)
        self.experiment_name = experiment_name or settings.MLFLOW_EXPERIMENT_NAME
        mlflow.set_experiment(self.experiment_name)
        self._active_run: mlflow.ActiveRun | None = None

    @contextmanager
    def start_run(
        self,
        run_name: str | None = None,
        tags: dict[str, str] | None = None,
    ) -> Iterator["ExperimentTracker"]:
        """Context manager that wraps an MLflow run."""
        with mlflow.start_run(run_name=run_name, tags=tags or {}) as run:
            self._active_run = run
            logger.info("MLflow run started", run_id=run.info.run_id, name=run_name)
            try:
                yield self
            finally:
                logger.info("MLflow run ended", run_id=run.info.run_id)

    def log_params(self, params: dict[str, Any]) -> None:
        """Log hyperparameters to MLflow."""
        mlflow.log_params({k: str(v) for k, v in params.items()})

    def log_metrics(self, metrics: dict[str, float], step: int | None = None) -> None:
        """Log evaluation metrics to MLflow."""
        mlflow.log_metrics({k: float(v) for k, v in metrics.items()}, step=step)

    def log_artifact(self, local_path: str, artifact_path: str | None = None) -> None:
        """Log a local file or directory as an artifact."""
        mlflow.log_artifact(local_path, artifact_path)

    def log_model(self, model: Any, artifact_path: str = "model", framework: str = "sklearn") -> str:
        """Log a model artifact; returns the model URI."""
        if framework == "sklearn":
            mlflow.sklearn.log_model(model, artifact_path)
        elif framework == "pytorch":
            mlflow.pytorch.log_model(model, artifact_path)
        elif framework == "xgboost":
            mlflow.xgboost.log_model(model, artifact_path)
        elif framework == "lightgbm":
            mlflow.lightgbm.log_model(model, artifact_path)
        else:
            mlflow.sklearn.log_model(model, artifact_path)

        run_id = self._active_run.info.run_id if self._active_run else "unknown"
        return f"runs:/{run_id}/{artifact_path}"

    def get_best_run(self, metric: str, ascending: bool = True) -> dict | None:
        """Return the best run in the current experiment by a given metric."""
        try:
            experiment = mlflow.get_experiment_by_name(self.experiment_name)
            if not experiment:
                return None
            runs = mlflow.search_runs(
                experiment_ids=[experiment.experiment_id],
                order_by=[f"metrics.{metric} {'ASC' if ascending else 'DESC'}"],
                max_results=1,
            )
            if runs.empty:
                return None
            return runs.iloc[0].to_dict()
        except Exception as exc:
            logger.warning("Could not retrieve best run", error=str(exc))
            return None

    def register_model(self, run_id: str, artifact_path: str, model_name: str) -> str:
        """Register a model in the MLflow Model Registry."""
        model_uri = f"runs:/{run_id}/{artifact_path}"
        result = mlflow.register_model(model_uri=model_uri, name=model_name)
        logger.info("Model registered", name=model_name, version=result.version)
        return result.version
