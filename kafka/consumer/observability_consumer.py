"""
Kafka consumer for observability data pipeline.
Consumes events from Kafka topics and routes them to Elasticsearch
and Prometheus remote-write endpoints.
"""
import json
import logging
from typing import Optional, Callable, List
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class ConsumerConfig:
    """Configuration for the observability consumer."""
    bootstrap_servers: str
    group_id: str = "observability-consumer"
    topics: Optional[List[str]] = None
    elasticsearch_url: str = "http://elasticsearch:9200"
    prometheus_remote_write_url: str = "http://prometheus:9090/api/v1/write"
    dead_letter_topic: str = "observability-dlq"
    max_poll_records: int = 500
    session_timeout_ms: int = 30000
    auto_offset_reset: str = "latest"

    def __post_init__(self):
        if self.topics is None:
            self.topics = [
                "observability-metrics",
                "observability-logs",
                "observability-traces",
            ]


class DeadLetterQueue:
    """Handles failed messages by routing to dead-letter topic."""
    def __init__(self, topic: str):
        self.topic = topic
        self.messages: List[dict] = []

    def send(self, original_message: dict, error: str):
        dlq_message = {
            "original": original_message,
            "error": error,
            "retry_count": original_message.get("_retry_count", 0) + 1,
        }
        self.messages.append(dlq_message)
        logger.warning("Message sent to DLQ: %s", error)
        return dlq_message

    def get_pending_count(self) -> int:
        return len(self.messages)


class ElasticsearchSink:
    """Sink for routing log events to Elasticsearch."""
    def __init__(self, url: str):
        self.url = url
        self._buffer: List[dict] = []
        self._flush_count = 0
        self.bulk_size = 100

    def write(self, event: dict) -> bool:
        self._buffer.append(event)
        if len(self._buffer) >= self.bulk_size:
            return self.flush()
        return True

    def flush(self) -> bool:
        if not self._buffer:
            return True
        try:
            bulk_body = []
            for doc in self._buffer:
                index_name = f"logs-{doc.get('service', 'unknown')}"
                bulk_body.append({"index": {"_index": index_name}})
                bulk_body.append(doc)
            self._flush_count += 1
            logger.info("Flushed %d documents to Elasticsearch", len(self._buffer))
            self._buffer.clear()
            return True
        except Exception as e:
            logger.error("Elasticsearch flush failed: %s", e)
            return False

    def get_stats(self) -> dict:
        return {
            "buffer_size": len(self._buffer),
            "flush_count": self._flush_count,
        }


class PrometheusRemoteWriteSink:
    """Sink for routing metric events to Prometheus remote-write."""
    def __init__(self, url: str):
        self.url = url
        self._buffer: List[dict] = []
        self._write_count = 0

    def write(self, event: dict) -> bool:
        metric = self._event_to_timeseries(event)
        if metric:
            self._buffer.append(metric)
            self._write_count += 1
            return True
        return False

    def _event_to_timeseries(self, event: dict) -> Optional[dict]:
        payload = event.get("payload", {})
        if "metric_name" not in payload or "value" not in payload:
            return None
        return {
            "labels": {
                "__name__": payload["metric_name"],
                "service": event.get("service", "unknown"),
                "environment": event.get("environment", "production"),
            },
            "samples": [
                {"value": payload["value"], "timestamp": event.get("timestamp")},
            ],
        }

    def flush(self) -> bool:
        if not self._buffer:
            return True
        logger.info("Flushed %d metrics to Prometheus remote-write", len(self._buffer))
        self._buffer.clear()
        return True

    def get_stats(self) -> dict:
        return {"write_count": self._write_count, "buffer_size": len(self._buffer)}


class ObservabilityConsumer:
    """Main consumer that routes events to appropriate sinks."""

    def __init__(self, config: ConsumerConfig):
        self.config = config
        self.dlq = DeadLetterQueue(config.dead_letter_topic)
        self.es_sink = ElasticsearchSink(config.elasticsearch_url)
        self.prom_sink = PrometheusRemoteWriteSink(config.prometheus_remote_write_url)
        self._processed_count = 0
        self._error_count = 0

    def process_message(self, raw_message: bytes) -> bool:
        """Process a single Kafka message and route to appropriate sink."""
        try:
            event = json.loads(raw_message.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            self.dlq.send({"raw": str(raw_message[:200])}, f"Parse error: {e}")
            self._error_count += 1
            return False

        event_type = event.get("event_type")
        success = False

        if event_type == "log":
            success = self.es_sink.write(event)
        elif event_type == "metric":
            success = self.prom_sink.write(event)
        elif event_type == "trace":
            success = self.es_sink.write(event)
        else:
            self.dlq.send(event, f"Unknown event type: {event_type}")
            self._error_count += 1
            return False

        if not success:
            self.dlq.send(event, f"Sink write failed for {event_type}")
            self._error_count += 1

        self._processed_count += 1
        return success

    def get_stats(self) -> dict:
        return {
            "processed": self._processed_count,
            "errors": self._error_count,
            "dlq_pending": self.dlq.get_pending_count(),
            "es_sink": self.es_sink.get_stats(),
            "prom_sink": self.prom_sink.get_stats(),
        }
