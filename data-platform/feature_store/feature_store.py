"""
Feature Store — centralized feature registry with online (Redis) and offline (lakehouse) serving.
"""

import json
import uuid
from datetime import datetime
from typing import Any

import pandas as pd
import redis
import structlog

from core.config import settings

logger = structlog.get_logger(__name__)

# Redis for online feature serving
_redis_client = redis.from_url(
    settings.REDIS_URL.replace("/0", f"/{settings.REDIS_FEATURE_STORE_DB}")
)

# In-memory registry (extend to DB for production)
_FEATURE_REGISTRY: dict[str, dict] = {}


class FeatureStore:
    """
    Centralized feature store with:
      - Feature registry & versioning
      - Online serving via Redis
      - Offline storage via lakehouse Parquet
      - Feature lineage tracking
    """

    def register_feature(
        self,
        name: str,
        description: str,
        entity_key: str,
        feature_type: str,
        source_dataset: str,
        transformation: str | None = None,
        tags: list[str] | None = None,
    ) -> dict:
        """Register a new feature definition."""
        feature_id = str(uuid.uuid4())
        registry_entry = {
            "id": feature_id,
            "name": name,
            "description": description,
            "entity_key": entity_key,
            "feature_type": feature_type,
            "source_dataset": source_dataset,
            "transformation": transformation,
            "tags": tags or [],
            "version": "1.0.0",
            "created_at": datetime.utcnow().isoformat(),
            "lineage": {
                "source": source_dataset,
                "transformation": transformation,
            },
        }
        _FEATURE_REGISTRY[name] = registry_entry
        logger.info("Feature registered", name=name, id=feature_id)
        return registry_entry

    def get_feature(self, name: str) -> dict | None:
        """Retrieve a feature definition from the registry."""
        feature = _FEATURE_REGISTRY.get(name)
        if not feature:
            logger.warning("Feature not found", name=name)
        return feature

    def serve_feature(self, name: str, entity_id: str) -> Any:
        """
        Online feature serving — look up feature value for an entity from Redis.
        Falls back to None if not available.
        """
        cache_key = f"feature:{name}:{entity_id}"
        raw = _redis_client.get(cache_key)
        if raw:
            return json.loads(raw)
        logger.debug("Feature cache miss", name=name, entity_id=entity_id)
        return None

    def update_feature(
        self,
        name: str,
        entity_id: str,
        value: Any,
        ttl_seconds: int = 86400,
    ) -> None:
        """
        Write a feature value to Redis for online serving.
        TTL defaults to 24 hours.
        """
        cache_key = f"feature:{name}:{entity_id}"
        _redis_client.setex(cache_key, ttl_seconds, json.dumps(value))
        logger.debug("Feature updated in online store", name=name, entity_id=entity_id)

    def bulk_update(self, name: str, df: pd.DataFrame, entity_col: str, value_col: str) -> int:
        """Bulk-load features from a DataFrame into Redis."""
        pipe = _redis_client.pipeline()
        for _, row in df.iterrows():
            cache_key = f"feature:{name}:{row[entity_col]}"
            pipe.setex(cache_key, 86400, json.dumps(row[value_col]))
        pipe.execute()
        logger.info("Bulk feature update", name=name, count=len(df))
        return len(df)

    def get_feature_vector(self, entity_id: str, feature_names: list[str]) -> dict[str, Any]:
        """Retrieve multiple features at once for a single entity (online serving)."""
        return {name: self.serve_feature(name, entity_id) for name in feature_names}

    def list_features(self, tag: str | None = None) -> list[dict]:
        """List all registered features, optionally filtered by tag."""
        features = list(_FEATURE_REGISTRY.values())
        if tag:
            features = [f for f in features if tag in f.get("tags", [])]
        return features

    def get_offline_features(
        self,
        name: str,
        entity_ids: list[str] | None = None,
    ) -> pd.DataFrame:
        """
        Retrieve offline feature data for training.
        In production this reads from lakehouse parquet files.
        """
        logger.info("Offline feature retrieval", name=name, entity_count=len(entity_ids or []))
        return pd.DataFrame()
