"""
Kafka producer for observability events.
Publishes metrics, logs, and traces to Kafka topics for downstream processing.
"""
import json
import time
import logging
from dataclasses import dataclass, asdict
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class ObservabilityEvent:
    """Represents an observability event (metric, log, or trace)."""
    event_type: str  # "metric", "log", "trace"
    service: str
    timestamp: str
    payload: dict
    environment: str = "production"
    host: Optional[str] = None
    trace_id: Optional[str] = None

    def to_json(self) -> str:
        return json.dumps(asdict(self), default=str)

    def validate(self) -> bool:
        if self.event_type not in ("metric", "log", "trace"):
            return False
        if not self.service or not self.timestamp:
            return False
        if not isinstance(self.payload, dict):
            return False
        return True


class ObservabilityProducer:
    """Kafka producer for observability data pipeline."""

    TOPIC_MAP = {
        "metric": "observability-metrics",
        "log": "observability-logs",
        "trace": "observability-traces",
    }

    def __init__(self, bootstrap_servers: str, config: Optional[dict] = None):
        self.bootstrap_servers = bootstrap_servers
        self.config = config or {}
        self._producer = None
        self._message_count = 0
        self._error_count = 0

    def connect(self):
        """Initialise Kafka producer connection."""
        try:
            from confluent_kafka import Producer
            producer_config = {
                "bootstrap.servers": self.bootstrap_servers,
                "acks": "all",
                "retries": 3,
                "retry.backoff.ms": 100,
                "linger.ms": 5,
                "batch.size": 16384,
                "compression.type": "snappy",
                "enable.idempotence": True,
            }
            producer_config.update(self.config)
            self._producer = Producer(producer_config)
            logger.info("Kafka producer connected to %s", self.bootstrap_servers)
        except ImportError:
            logger.warning("confluent_kafka not available, using mock producer")
            self._producer = MockProducer()

    def send_event(self, event: ObservabilityEvent) -> bool:
        """Send an observability event to the appropriate Kafka topic."""
        if not event.validate():
            logger.error("Invalid event: %s", event)
            self._error_count += 1
            return False

        topic = self.TOPIC_MAP.get(event.event_type)
        if not topic:
            logger.error("Unknown event type: %s", event.event_type)
            self._error_count += 1
            return False

        try:
            key = f"{event.service}:{event.event_type}"
            self._producer.produce(
                topic=topic,
                key=key.encode("utf-8"),
                value=event.to_json().encode("utf-8"),
                callback=self._delivery_callback,
            )
            self._message_count += 1
            return True
        except Exception as e:
            logger.error("Failed to send event: %s", e)
            self._error_count += 1
            return False

    def flush(self, timeout: float = 10.0):
        """Flush pending messages."""
        if self._producer:
            self._producer.flush(timeout)

    def get_stats(self) -> dict:
        """Return producer statistics."""
        return {
            "messages_sent": self._message_count,
            "errors": self._error_count,
            "error_rate": self._error_count / max(self._message_count, 1),
        }

    @staticmethod
    def _delivery_callback(err, msg):
        if err:
            logger.error("Delivery failed for %s: %s", msg.key(), err)
        else:
            logger.debug("Delivered to %s [%d] @ %d", msg.topic(), msg.partition(), msg.offset())


class MockProducer:
    """Mock producer for testing without Kafka."""
    def __init__(self):
        self.messages = []

    def produce(self, topic, key, value, callback=None):
        self.messages.append({"topic": topic, "key": key, "value": value})
        count = len(self.messages)
        if callback:
            msg_obj = type("Msg", (), {
                "key": lambda s: key,
                "topic": lambda s: topic,
                "partition": lambda s: 0,
                "offset": lambda s: count,
            })()
            callback(None, msg_obj)

    def flush(self, timeout=None):
        pass
