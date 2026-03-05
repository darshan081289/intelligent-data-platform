"""
Model monitoring — data drift detection, prediction distribution shift,
performance degradation alerts.
"""

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
import structlog
from scipy import stats

logger = structlog.get_logger(__name__)


@dataclass
class DriftReport:
    feature: str
    drift_detected: bool
    test_statistic: float
    p_value: float
    drift_type: str  # ks, chi2, psi
    reference_mean: float | None = None
    current_mean: float | None = None


@dataclass
class MonitoringReport:
    model_id: str
    drift_reports: list[DriftReport]
    overall_drift_detected: bool
    drift_features_count: int
    performance_metrics: dict
    alert_level: str  # ok, warning, critical


class ModelMonitor:
    """
    Monitor model health by detecting:
      - Feature drift (Kolmogorov-Smirnov test for numerical features)
      - Category drift (Chi-square test for categorical features)
      - PSI (Population Stability Index)
      - Prediction distribution shifts
    """

    PSI_ALERT_THRESHOLD = 0.2
    KS_P_VALUE_THRESHOLD = 0.05

    def detect_drift(
        self,
        reference: pd.DataFrame,
        current: pd.DataFrame,
        model_id: str = "unknown",
    ) -> MonitoringReport:
        """Run drift detection comparing a reference and current dataset."""
        drift_reports: list[DriftReport] = []
        common_cols = [c for c in reference.columns if c in current.columns]

        for col in common_cols:
            report = self._check_feature_drift(reference[col], current[col], col)
            drift_reports.append(report)

        drifted = [r for r in drift_reports if r.drift_detected]
        alert_level = "ok"
        if len(drifted) > len(common_cols) * 0.5:
            alert_level = "critical"
        elif len(drifted) > 0:
            alert_level = "warning"

        logger.info(
            "Drift detection complete",
            model_id=model_id,
            total_features=len(common_cols),
            drifted_features=len(drifted),
            alert_level=alert_level,
        )
        return MonitoringReport(
            model_id=model_id,
            drift_reports=drift_reports,
            overall_drift_detected=len(drifted) > 0,
            drift_features_count=len(drifted),
            performance_metrics={},
            alert_level=alert_level,
        )

    def _check_feature_drift(
        self, reference: pd.Series, current: pd.Series, feature_name: str
    ) -> DriftReport:
        """Kolmogorov-Smirnov test for numerical, chi-square for categorical."""
        try:
            if pd.api.types.is_numeric_dtype(reference):
                stat, p_value = stats.ks_2samp(
                    reference.dropna().values, current.dropna().values
                )
                return DriftReport(
                    feature=feature_name,
                    drift_detected=p_value < self.KS_P_VALUE_THRESHOLD,
                    test_statistic=round(float(stat), 4),
                    p_value=round(float(p_value), 4),
                    drift_type="ks",
                    reference_mean=round(float(reference.mean()), 4),
                    current_mean=round(float(current.mean()), 4),
                )
            else:
                ref_counts = reference.value_counts(normalize=True)
                cur_counts = current.value_counts(normalize=True)
                all_cats = set(ref_counts.index) | set(cur_counts.index)
                ref_arr = np.array([ref_counts.get(c, 0) for c in all_cats])
                cur_arr = np.array([cur_counts.get(c, 0) for c in all_cats])
                # Avoid zero division
                ref_arr = np.where(ref_arr == 0, 1e-8, ref_arr)
                cur_arr = np.where(cur_arr == 0, 1e-8, cur_arr)
                stat, p_value = stats.chisquare(cur_arr, ref_arr)
                return DriftReport(
                    feature=feature_name,
                    drift_detected=p_value < self.KS_P_VALUE_THRESHOLD,
                    test_statistic=round(float(stat), 4),
                    p_value=round(float(p_value), 4),
                    drift_type="chi2",
                )
        except Exception as exc:
            logger.warning("Drift check failed", feature=feature_name, error=str(exc))
            return DriftReport(
                feature=feature_name,
                drift_detected=False,
                test_statistic=0.0,
                p_value=1.0,
                drift_type="error",
            )

    def compute_psi(self, reference: pd.Series, current: pd.Series, bins: int = 10) -> float:
        """Compute Population Stability Index."""
        ref_pct = pd.cut(reference, bins=bins).value_counts(normalize=True).sort_index()
        cur_pct = pd.cut(current, bins=ref_pct.index, include_lowest=True).value_counts(normalize=True).sort_index()
        ref_vals = np.where(ref_pct.values == 0, 1e-4, ref_pct.values)
        cur_vals = np.where(cur_pct.values == 0, 1e-4, cur_pct.values)
        psi = float(np.sum((cur_vals - ref_vals) * np.log(cur_vals / ref_vals)))
        return round(psi, 4)
