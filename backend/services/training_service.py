"""
Training Service — orchestrates model training pipelines via MLflow.
"""

import uuid
from datetime import datetime
from typing import Any

try:
    import mlflow
    import mlflow.sklearn
except ImportError:
    mlflow = None  # type: ignore
import numpy as np
import pandas as pd
import structlog
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier, IsolationForest
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (
    accuracy_score, f1_score, mean_squared_error, r2_score, roc_auc_score,
)
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from models.orm import Dataset, MLModel

logger = structlog.get_logger(__name__)


class TrainingService:
    """Train and register ML models using MLflow tracking."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        mlflow.set_tracking_uri(settings.MLFLOW_TRACKING_URI)
        mlflow.set_experiment(settings.MLFLOW_EXPERIMENT_NAME)

    async def create_training_job(self, request: Any) -> tuple[str, str]:
        """Create a model record in the DB and return (model_id, run_id)."""
        run_id = str(uuid.uuid4())
        model = MLModel(
            id=str(uuid.uuid4()),
            name=request.model_name,
            model_type=request.model_type,
            framework=request.framework,
            status="training",
            hyperparameters=request.hyperparameters,
            target_column=request.target_column,
            feature_columns={"columns": request.feature_columns or []},
            dataset_id=request.dataset_id,
        )
        self.db.add(model)
        await self.db.commit()
        return model.id, run_id

    async def run_training(self, model_id: str, request: Any) -> None:
        """Execute the training pipeline (runs in background task)."""
        try:
            result = await self.db.execute(select(Dataset).where(Dataset.id == request.dataset_id))
            dataset = result.scalar_one_or_none()
            if not dataset or not dataset.storage_path:
                raise ValueError(f"Dataset {request.dataset_id} not found or missing storage path")

            df = pd.read_parquet(dataset.storage_path)

            feature_cols = request.feature_columns or [c for c in df.columns if c != request.target_column]
            X = df[feature_cols].fillna(0)
            y = df[request.target_column] if request.target_column else None

            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=request.test_size, random_state=42
            ) if y is not None else (X, X, None, None)

            scaler = StandardScaler()
            X_train_s = scaler.fit_transform(X_train)
            X_test_s = scaler.transform(X_test)

            with mlflow.start_run() as run:
                model_obj = self._build_model(request.model_type, request.framework, request.hyperparameters)
                model_obj.fit(X_train_s, y_train)
                metrics = self._evaluate(model_obj, X_test_s, y_test, request.model_type)

                mlflow.log_params(request.hyperparameters)
                mlflow.log_metrics({k: float(v) for k, v in metrics.items()})
                mlflow.sklearn.log_model(model_obj, "model")

                model_uri = f"runs:/{run.info.run_id}/model"
                await self._update_model_record(model_id, run.info.run_id, model_uri, metrics)

            logger.info("Training complete", model_id=model_id, metrics=metrics)

        except Exception as exc:
            logger.error("Training failed", model_id=model_id, error=str(exc))
            await self._mark_failed(model_id, str(exc))

    def _build_model(self, model_type: str, framework: str, hyperparams: dict) -> Any:
        """Instantiate the right estimator."""
        if model_type == "classification":
            if framework == "xgboost":
                from xgboost import XGBClassifier
                return XGBClassifier(**hyperparams, eval_metric="logloss")
            if framework == "lightgbm":
                from lightgbm import LGBMClassifier
                return LGBMClassifier(**hyperparams)
            return RandomForestClassifier(**hyperparams)
        elif model_type == "regression":
            if framework == "xgboost":
                from xgboost import XGBRegressor
                return XGBRegressor(**hyperparams)
            return Ridge(**hyperparams)
        elif model_type == "anomaly_detection":
            return IsolationForest(**hyperparams)
        else:
            return RandomForestClassifier(**hyperparams)

    def _evaluate(self, model: Any, X_test: np.ndarray, y_test: Any, model_type: str) -> dict:
        """Compute evaluation metrics."""
        if y_test is None:
            return {}
        preds = model.predict(X_test)
        if model_type == "classification":
            metrics = {
                "accuracy": accuracy_score(y_test, preds),
                "f1": f1_score(y_test, preds, average="weighted"),
            }
            if hasattr(model, "predict_proba"):
                try:
                    probas = model.predict_proba(X_test)[:, 1]
                    metrics["roc_auc"] = roc_auc_score(y_test, probas)
                except Exception:
                    pass
            return metrics
        else:
            mse = mean_squared_error(y_test, preds)
            return {"rmse": float(np.sqrt(mse)), "r2": r2_score(y_test, preds)}

    async def _update_model_record(
        self, model_id: str, run_id: str, model_uri: str, metrics: dict
    ) -> None:
        result = await self.db.execute(select(MLModel).where(MLModel.id == model_id))
        model = result.scalar_one_or_none()
        if model:
            model.status = "ready"
            model.mlflow_run_id = run_id
            model.mlflow_model_uri = model_uri
            model.metrics = metrics
            model.trained_at = datetime.utcnow()
            await self.db.commit()

    async def _mark_failed(self, model_id: str, error: str) -> None:
        result = await self.db.execute(select(MLModel).where(MLModel.id == model_id))
        model = result.scalar_one_or_none()
        if model:
            model.status = "failed"
            model.metrics = {"error": error}
            await self.db.commit()

    async def get_run_status(self, run_id: str) -> dict:
        try:
            run = mlflow.get_run(run_id)
            return {"run_id": run_id, "status": run.info.status, "metrics": run.data.metrics}
        except Exception:
            return {"run_id": run_id, "status": "unknown"}
