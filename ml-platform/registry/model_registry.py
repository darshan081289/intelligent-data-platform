"""
Model Registry — manage model versions, stages, and champion/challenger selection.
"""

from typing import Any

import mlflow
from mlflow.tracking import MlflowClient
import structlog

from core.config import settings

logger = structlog.get_logger(__name__)


class ModelRegistry:
    """
    Manages the full model lifecycle:
      - Model registration
      - Stage transitions (Staging → Production → Archived)
      - Champion/Challenger selection
      - Model metadata retrieval
    """

    STAGES = ["None", "Staging", "Production", "Archived"]

    def __init__(self) -> None:
        mlflow.set_tracking_uri(settings.MLFLOW_TRACKING_URI)
        self.client = MlflowClient()

    def register(self, run_id: str, artifact_path: str, model_name: str) -> str:
        """Register a new model version."""
        model_uri = f"runs:/{run_id}/{artifact_path}"
        version = mlflow.register_model(model_uri=model_uri, name=model_name)
        logger.info("Model registered", name=model_name, version=version.version)
        return version.version

    def transition_stage(self, model_name: str, version: str, stage: str, archive_existing: bool = True) -> None:
        """Transition a model version to a new stage."""
        if stage not in self.STAGES:
            raise ValueError(f"Invalid stage: {stage}. Must be one of {self.STAGES}")
        self.client.transition_model_version_stage(
            name=model_name,
            version=str(version),
            stage=stage,
            archive_existing_versions=archive_existing,
        )
        logger.info("Model stage transitioned", name=model_name, version=version, stage=stage)

    def promote_to_production(self, model_name: str, version: str) -> None:
        """Shortcut to promote a model version to Production."""
        self.transition_stage(model_name, version, "Production")

    def get_production_model(self, model_name: str) -> Any:
        """Load the Production model artifact."""
        model_uri = f"models:/{model_name}/Production"
        try:
            return mlflow.sklearn.load_model(model_uri)
        except Exception:
            return mlflow.pyfunc.load_model(model_uri)

    def get_model_versions(self, model_name: str) -> list[dict]:
        """List all versions of a registered model."""
        try:
            versions = self.client.search_model_versions(f"name='{model_name}'")
            return [
                {
                    "version": v.version,
                    "stage": v.current_stage,
                    "status": v.status,
                    "run_id": v.run_id,
                    "created_at": v.creation_timestamp,
                }
                for v in versions
            ]
        except Exception as exc:
            logger.warning("Could not retrieve model versions", error=str(exc))
            return []

    def delete_model_version(self, model_name: str, version: str) -> None:
        """Delete a specific model version."""
        self.client.delete_model_version(name=model_name, version=str(version))
        logger.info("Model version deleted", name=model_name, version=version)

    def compare_models(self, model_name: str, metric: str) -> list[dict]:
        """Compare model versions by a metric (A/B test style)."""
        versions = self.get_model_versions(model_name)
        metrics = []
        for v in versions:
            try:
                run = self.client.get_run(v["run_id"])
                metric_value = run.data.metrics.get(metric)
                metrics.append({**v, "metric": metric, "value": metric_value})
            except Exception:
                pass
        return sorted(metrics, key=lambda x: x.get("value") or float("inf"))
