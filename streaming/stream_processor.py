"""
Streaming Analytics — Kafka producer/consumer with real-time event processing,
anomaly detection, fraud detection and real-time predictions.
"""

import json
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

import structlog

from core.config import settings

logger = structlog.get_logger(__name__)


@dataclass
class StreamEvent:
    event_id: str
    event_type: str
    timestamp: str
    payload: dict
    source: str = "unknown"


class KafkaProducer:
    """High-level Kafka producer with JSON serialization."""

    def __init__(self, bootstrap_servers: str | None = None) -> None:
        self.bootstrap_servers = bootstrap_servers or settings.KAFKA_BOOTSTRAP_SERVERS
        self._producer = None

    def _connect(self) -> None:
        from confluent_kafka import Producer
        self._producer = Producer({"bootstrap.servers": self.bootstrap_servers})
        logger.info("Kafka producer connected", servers=self.bootstrap_servers)

    def send(self, topic: str, payload: dict, key: str | None = None) -> None:
        if self._producer is None:
            self._connect()
        self._producer.produce(
            topic=topic,
            key=(key or str(uuid.uuid4())).encode("utf-8"),
            value=json.dumps(payload).encode("utf-8"),
            callback=self._delivery_report,
        )
        self._producer.poll(0)

    def flush(self) -> None:
        if self._producer:
            self._producer.flush()

    @staticmethod
    def _delivery_report(err, msg) -> None:
        if err is not None:
            logger.error("Kafka delivery failed", error=str(err))
        else:
            logger.debug("Kafka message delivered", topic=msg.topic(), partition=msg.partition())

    def __del__(self):
        self.flush()


class StreamProcessor:
    """
    Real-time stream processor with pluggable event handlers.
    Supports anomaly detection, fraud detection, and prediction pipelines.
    """

    def __init__(
        self,
        bootstrap_servers: str | None = None,
        group_id: str | None = None,
    ) -> None:
        self.bootstrap_servers = bootstrap_servers or settings.KAFKA_BOOTSTRAP_SERVERS
        self.group_id = group_id or settings.KAFKA_GROUP_ID
        self._handlers: dict[str, list[Callable[[StreamEvent], None]]] = {}
        self._consumer = None
        self._running = False

    def register_handler(self, event_type: str, handler: Callable[[StreamEvent], None]) -> None:
        """Register a handler for a specific event type."""
        if event_type not in self._handlers:
            self._handlers[event_type] = []
        self._handlers[event_type].append(handler)
        logger.info("Handler registered", event_type=event_type)

    def _connect(self, topics: list[str]) -> None:
        from confluent_kafka import Consumer
        conf = {
            "bootstrap.servers": self.bootstrap_servers,
            "group.id": self.group_id,
            "auto.offset.reset": settings.KAFKA_AUTO_OFFSET_RESET,
            "enable.auto.commit": True,
        }
        self._consumer = Consumer(conf)
        self._consumer.subscribe(topics)
        logger.info("Stream processor consumer connected", topics=topics)

    def process(self, topics: list[str], max_messages: int | None = None) -> None:
        """Start consuming and processing events from Kafka topics."""
        self._connect(topics)
        self._running = True
        processed = 0
        logger.info("Stream processing started", topics=topics)

        try:
            while self._running:
                msg = self._consumer.poll(1.0)
                if msg is None:
                    continue
                if msg.error():
                    logger.error("Kafka consumer error", error=str(msg.error()))
                    continue

                try:
                    raw = json.loads(msg.value().decode("utf-8"))
                    event = StreamEvent(
                        event_id=raw.get("event_id", str(uuid.uuid4())),
                        event_type=raw.get("event_type", "unknown"),
                        timestamp=raw.get("timestamp", datetime.utcnow().isoformat()),
                        payload=raw.get("payload", raw),
                        source=raw.get("source", msg.topic()),
                    )
                    self._dispatch(event)
                    processed += 1
                except Exception as exc:
                    logger.error("Event processing failed", error=str(exc))

                if max_messages and processed >= max_messages:
                    break
        finally:
            self._consumer.close()
            logger.info("Stream processing stopped", processed_count=processed)

    def _dispatch(self, event: StreamEvent) -> None:
        handlers = self._handlers.get(event.event_type, []) + self._handlers.get("*", [])
        for handler in handlers:
            try:
                handler(event)
            except Exception as exc:
                logger.error("Handler error", handler=handler.__name__, error=str(exc))

    def stop(self) -> None:
        self._running = False


class RealTimeAnomalyDetector:
    """Online anomaly detection on streaming events using sliding window statistics."""

    def __init__(self, window_size: int = 100, n_sigma: float = 3.0) -> None:
        self.window_size = window_size
        self.n_sigma = n_sigma
        self._windows: dict[str, list[float]] = {}

    def detect(self, metric_name: str, value: float) -> dict:
        """Detect if a value is anomalous relative to recent history."""
        if metric_name not in self._windows:
            self._windows[metric_name] = []

        window = self._windows[metric_name]
        window.append(value)
        if len(window) > self.window_size:
            window.pop(0)

        if len(window) < 10:
            return {"metric": metric_name, "value": value, "is_anomaly": False, "z_score": 0.0}

        import numpy as np
        mean = np.mean(window)
        std = np.std(window) + 1e-8
        z_score = abs((value - mean) / std)
        is_anomaly = z_score > self.n_sigma

        if is_anomaly:
            logger.warning("Anomaly detected", metric=metric_name, value=value, z_score=round(z_score, 2))

        return {
            "metric": metric_name,
            "value": value,
            "is_anomaly": is_anomaly,
            "z_score": round(float(z_score), 4),
            "window_mean": round(float(mean), 4),
            "window_std": round(float(std), 4),
        }


class FraudDetector:
    """Real-time fraud detection using rule-based and ML scoring."""

    # Hard-coded fraud rules
    RULES = [
        {"name": "high_amount", "condition": lambda e: e.payload.get("amount", 0) > 10000},
        {"name": "unusual_country", "condition": lambda e: e.payload.get("country") in ["XX", "YY"]},
        {"name": "rapid_succession", "condition": lambda e: e.payload.get("txn_count_1h", 0) > 20},
    ]

    def score(self, event: StreamEvent) -> dict:
        """Score a transaction event for fraud risk."""
        triggered_rules = [r["name"] for r in self.RULES if r["condition"](event)]
        fraud_score = min(1.0, len(triggered_rules) * 0.35)
        is_fraud = fraud_score >= 0.7

        if is_fraud:
            logger.warning("Fraud detected", event_id=event.event_id, score=fraud_score, rules=triggered_rules)

        return {
            "event_id": event.event_id,
            "fraud_score": round(fraud_score, 4),
            "is_fraud": is_fraud,
            "triggered_rules": triggered_rules,
            "recommendation": "BLOCK" if is_fraud else "ALLOW",
        }
