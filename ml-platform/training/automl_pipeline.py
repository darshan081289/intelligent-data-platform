"""
AutoML Training Pipeline with hyperparameter tuning and cross-validation.
Supports classification, regression, clustering, and anomaly detection.
"""

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
import structlog
from sklearn.model_selection import cross_val_score, train_test_split, GridSearchCV, RandomizedSearchCV
from sklearn.pipeline import Pipeline as SkPipeline
from sklearn.preprocessing import StandardScaler, LabelEncoder

from ml_platform.experiments.experiment_tracker import ExperimentTracker

logger = structlog.get_logger(__name__)


@dataclass
class TrainingConfig:
    """Configuration for a training run."""
    model_type: str  # classification, regression, clustering, anomaly_detection
    framework: str = "sklearn"
    hyperparameters: dict = field(default_factory=dict)
    test_size: float = 0.2
    cv_folds: int = 5
    tune_hyperparameters: bool = False
    tuning_strategy: str = "random"  # grid, random
    tuning_n_iter: int = 20
    random_state: int = 42
    run_name: str | None = None
    tags: dict = field(default_factory=dict)


@dataclass
class TrainingArtifacts:
    model: Any
    scaler: StandardScaler
    metrics: dict
    feature_importances: dict | None = None
    model_uri: str = ""


class AutoMLPipeline:
    """
    Full AutoML pipeline: preprocessing → training → evaluation → registration.
    """

    def __init__(self, tracker: ExperimentTracker | None = None) -> None:
        self.tracker = tracker or ExperimentTracker()

    def fit(
        self,
        X: pd.DataFrame,
        y: pd.Series | None,
        config: TrainingConfig,
    ) -> TrainingArtifacts:
        """Fit the pipeline and return training artifacts."""
        logger.info("Starting AutoML pipeline", model_type=config.model_type, framework=config.framework)

        X_filled = X.fillna(0)
        X_train, X_test, y_train, y_test = train_test_split(
            X_filled, y, test_size=config.test_size, random_state=config.random_state
        ) if y is not None else (X_filled, X_filled, None, None)

        scaler = StandardScaler()
        X_train_s = scaler.fit_transform(X_train)
        X_test_s = scaler.transform(X_test)

        model = self._build_estimator(config)

        if config.tune_hyperparameters and y_train is not None:
            model = self._tune(model, X_train_s, y_train, config)

        model.fit(X_train_s, y_train)
        metrics = self._evaluate(model, X_test_s, y_test, config.model_type)

        importances: dict | None = None
        if hasattr(model, "feature_importances_"):
            importances = dict(zip(X.columns, model.feature_importances_.tolist()))

        with self.tracker.start_run(run_name=config.run_name, tags=config.tags) as tracker:
            tracker.log_params(config.hyperparameters)
            tracker.log_metrics(metrics)
            model_uri = tracker.log_model(model, framework=config.framework)

        logger.info("Training complete", metrics=metrics)
        return TrainingArtifacts(
            model=model, scaler=scaler, metrics=metrics,
            feature_importances=importances, model_uri=model_uri
        )

    def _build_estimator(self, config: TrainingConfig) -> Any:
        hp = config.hyperparameters
        if config.model_type == "classification":
            if config.framework == "xgboost":
                from xgboost import XGBClassifier
                return XGBClassifier(**hp, eval_metric="logloss", random_state=config.random_state)
            if config.framework == "lightgbm":
                from lightgbm import LGBMClassifier
                return LGBMClassifier(**hp, random_state=config.random_state)
            from sklearn.ensemble import RandomForestClassifier
            return RandomForestClassifier(**hp, random_state=config.random_state)
        elif config.model_type == "regression":
            if config.framework == "xgboost":
                from xgboost import XGBRegressor
                return XGBRegressor(**hp, random_state=config.random_state)
            from sklearn.linear_model import Ridge
            return Ridge(**hp)
        elif config.model_type == "clustering":
            from sklearn.cluster import KMeans
            return KMeans(**hp, random_state=config.random_state)
        elif config.model_type == "anomaly_detection":
            from sklearn.ensemble import IsolationForest
            return IsolationForest(**hp, random_state=config.random_state)
        else:
            from sklearn.ensemble import RandomForestClassifier
            return RandomForestClassifier(**hp, random_state=config.random_state)

    def _tune(self, model: Any, X: np.ndarray, y: np.ndarray, config: TrainingConfig) -> Any:
        """Run hyperparameter search."""
        param_grid = config.hyperparameters.get("_param_grid", {})
        if not param_grid:
            return model
        if config.tuning_strategy == "grid":
            search = GridSearchCV(model, param_grid, cv=config.cv_folds, n_jobs=-1, verbose=1)
        else:
            search = RandomizedSearchCV(
                model, param_grid, n_iter=config.tuning_n_iter,
                cv=config.cv_folds, n_jobs=-1, random_state=config.random_state, verbose=1
            )
        search.fit(X, y)
        logger.info("Hyperparameter tuning complete", best_params=search.best_params_)
        return search.best_estimator_

    def _evaluate(self, model: Any, X_test: np.ndarray, y_test: Any, model_type: str) -> dict:
        if y_test is None:
            return {}
        from sklearn.metrics import accuracy_score, f1_score, mean_squared_error, r2_score
        preds = model.predict(X_test)
        if model_type == "classification":
            metrics = {
                "accuracy": round(float(accuracy_score(y_test, preds)), 4),
                "f1": round(float(f1_score(y_test, preds, average="weighted")), 4),
            }
            if hasattr(model, "predict_proba"):
                try:
                    from sklearn.metrics import roc_auc_score
                    proba = model.predict_proba(X_test)[:, 1]
                    metrics["roc_auc"] = round(float(roc_auc_score(y_test, proba)), 4)
                except Exception:
                    pass
            return metrics
        elif model_type == "regression":
            rmse = float(np.sqrt(mean_squared_error(y_test, preds)))
            return {"rmse": round(rmse, 4), "r2": round(float(r2_score(y_test, preds)), 4)}
        return {}
