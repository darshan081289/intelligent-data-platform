"""
Pytest shared fixtures for the Intelligent Data Analytics Platform test suite.
"""

import os
import sys
import pytest
import pandas as pd
import numpy as np
from unittest.mock import AsyncMock, MagicMock

# Ensure project directories are on Python path
ROOT = os.path.dirname(os.path.dirname(__file__))
for path in ["backend", "data-platform", "ml-platform", "nlp-engine", "streaming"]:
    full_path = os.path.join(ROOT, path)
    if full_path not in sys.path:
        sys.path.insert(0, full_path)


@pytest.fixture
def sample_df():
    """Return a small sample DataFrame for testing."""
    np.random.seed(42)
    n = 100
    return pd.DataFrame({
        "customer_id": [f"C{i:04d}" for i in range(n)],
        "age": np.random.randint(18, 75, n),
        "income": np.random.normal(55000, 20000, n),
        "tenure_months": np.random.randint(1, 120, n),
        "churn": np.random.randint(0, 2, n),
        "segment": np.random.choice(["premium", "standard", "basic"], n),
    })


@pytest.fixture
def time_series_df():
    """Return a time-series DataFrame for forecasting tests."""
    dates = pd.date_range("2022-01-01", periods=365, freq="D")
    trend = np.linspace(100, 200, 365)
    seasonality = 20 * np.sin(2 * np.pi * np.arange(365) / 365)
    noise = np.random.normal(0, 5, 365)
    return pd.DataFrame({"date": dates, "revenue": trend + seasonality + noise})


@pytest.fixture
def mock_db():
    """Async mock database session."""
    session = AsyncMock()
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.refresh = AsyncMock()
    session.add = MagicMock()
    session.delete = MagicMock()
    return session


@pytest.fixture
def mock_redis():
    """Mock Redis client."""
    r = MagicMock()
    r.get.return_value = None
    r.setex.return_value = True
    r.pipeline.return_value.__enter__ = MagicMock(return_value=r)
    r.pipeline.return_value.__exit__ = MagicMock(return_value=False)
    return r
