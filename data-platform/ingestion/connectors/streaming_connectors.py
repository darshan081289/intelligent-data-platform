"""
Kafka streaming connector with consumer group management and offset tracking.
"""

import json
import time
from typing import Any, Callable

import pandas as pd
import structlog

from data_platform.ingestion.base_connector import BaseConnector, IngestionConfig

logger = structlog.get_logger(__name__)


class KafkaConnector(BaseConnector):
    """Kafka consumer connector for streaming ingestion."""

    def __init__(self, config: IngestionConfig) -> None:
        super().__init__(config)
        self._consumer = None

    def connect(self) -> None:
        from confluent_kafka import Consumer

        params = self.config.connection_params
        conf = {
            "bootstrap.servers": params.get("bootstrap_servers", "localhost:9092"),
            "group.id": params.get("group_id", "idp-ingestor"),
            "auto.offset.reset": params.get("auto_offset_reset", "earliest"),
            "enable.auto.commit": False,
            "session.timeout.ms": 10000,
        }
        self._consumer = Consumer(conf)
        topics = params.get("topics", [])
        self._consumer.subscribe(topics)
        logger.info("Kafka consumer connected", topics=topics)

    def disconnect(self) -> None:
        if self._consumer:
            self._consumer.close()

    def read(self) -> pd.DataFrame:
        """Poll messages up to batch_size or timeout, return as DataFrame."""
        params = self.config.connection_params
        timeout_seconds: float = params.get("poll_timeout_seconds", 30.0)
        max_messages: int = self.config.batch_size
        records: list[dict[str, Any]] = []
        deadline = time.time() + timeout_seconds

        while len(records) < max_messages and time.time() < deadline:
            msg = self._consumer.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                logger.error("Kafka consumer error", error=str(msg.error()))
                continue
            try:
                value = json.loads(msg.value().decode("utf-8"))
                if isinstance(value, dict):
                    value["_kafka_offset"] = msg.offset()
                    value["_kafka_partition"] = msg.partition()
                    value["_kafka_topic"] = msg.topic()
                    records.append(value)
                elif isinstance(value, list):
                    records.extend(value)
            except json.JSONDecodeError as exc:
                logger.warning("Failed to decode Kafka message", error=str(exc))

        self._consumer.commit()
        logger.info("Kafka batch ingested", message_count=len(records))
        return pd.json_normalize(records) if records else pd.DataFrame()

    def get_schema(self) -> dict:
        """Schema is detected dynamically from the first batch."""
        df = self.read()
        return {"columns": list(df.columns), "dtypes": df.dtypes.astype(str).to_dict()}

    def stream(self, handler: Callable[[pd.DataFrame], None]) -> None:
        """Continuous streaming mode: call *handler* with each batch."""
        logger.info("Starting continuous Kafka stream")
        while True:
            batch = self.read()
            if not batch.empty:
                handler(batch)
