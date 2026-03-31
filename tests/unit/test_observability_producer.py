"""Unit tests for Kafka observability producer."""
import json
import sys
import os
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from kafka.producer.observability_producer import (
    ObservabilityEvent,
    ObservabilityProducer,
    MockProducer,
)


class TestObservabilityEvent:
    """Tests for ObservabilityEvent dataclass."""

    def test_valid_metric_event(self):
        event = ObservabilityEvent(
            event_type="metric",
            service="api-gateway",
            timestamp="2026-03-31T12:00:00Z",
            payload={"metric_name": "http_requests_total", "value": 42},
        )
        assert event.validate() is True

    def test_valid_log_event(self):
        event = ObservabilityEvent(
            event_type="log",
            service="auth-service",
            timestamp="2026-03-31T12:00:00Z",
            payload={"message": "User login failed", "level": "ERROR"},
        )
        assert event.validate() is True

    def test_valid_trace_event(self):
        event = ObservabilityEvent(
            event_type="trace",
            service="payment-service",
            timestamp="2026-03-31T12:00:00Z",
            payload={"span_id": "abc123", "duration_ms": 45.2},
            trace_id="trace-001",
        )
        assert event.validate() is True

    def test_invalid_event_type(self):
        event = ObservabilityEvent(
            event_type="unknown",
            service="test",
            timestamp="2026-03-31T12:00:00Z",
            payload={},
        )
        assert event.validate() is False

    def test_empty_service_fails_validation(self):
        event = ObservabilityEvent(
            event_type="metric",
            service="",
            timestamp="2026-03-31T12:00:00Z",
            payload={"value": 1},
        )
        assert event.validate() is False

    def test_empty_timestamp_fails_validation(self):
        event = ObservabilityEvent(
            event_type="log",
            service="test",
            timestamp="",
            payload={"message": "test"},
        )
        assert event.validate() is False

    def test_non_dict_payload_fails_validation(self):
        event = ObservabilityEvent(
            event_type="metric",
            service="test",
            timestamp="2026-03-31T12:00:00Z",
            payload="not a dict",
        )
        assert event.validate() is False

    def test_to_json_output(self):
        event = ObservabilityEvent(
            event_type="metric",
            service="test-svc",
            timestamp="2026-03-31T12:00:00Z",
            payload={"value": 100},
        )
        result = json.loads(event.to_json())
        assert result["event_type"] == "metric"
        assert result["service"] == "test-svc"
        assert result["payload"]["value"] == 100

    def test_default_environment(self):
        event = ObservabilityEvent(
            event_type="log",
            service="test",
            timestamp="2026-03-31T12:00:00Z",
            payload={},
        )
        assert event.environment == "production"

    def test_custom_environment(self):
        event = ObservabilityEvent(
            event_type="log",
            service="test",
            timestamp="2026-03-31T12:00:00Z",
            payload={},
            environment="staging",
        )
        assert event.environment == "staging"


class TestObservabilityProducer:
    """Tests for ObservabilityProducer."""

    def test_topic_map_metric(self):
        assert ObservabilityProducer.TOPIC_MAP["metric"] == "observability-metrics"

    def test_topic_map_log(self):
        assert ObservabilityProducer.TOPIC_MAP["log"] == "observability-logs"

    def test_topic_map_trace(self):
        assert ObservabilityProducer.TOPIC_MAP["trace"] == "observability-traces"

    def test_initial_stats(self):
        producer = ObservabilityProducer("localhost:9092")
        stats = producer.get_stats()
        assert stats["messages_sent"] == 0
        assert stats["errors"] == 0
        assert stats["error_rate"] == 0.0

    def test_send_invalid_event_increments_errors(self):
        producer = ObservabilityProducer("localhost:9092")
        producer._producer = MockProducer()
        invalid_event = ObservabilityEvent(
            event_type="invalid",
            service="test",
            timestamp="2026-03-31T12:00:00Z",
            payload={},
        )
        result = producer.send_event(invalid_event)
        assert result is False
        assert producer.get_stats()["errors"] == 1

    def test_send_valid_event_with_mock(self):
        producer = ObservabilityProducer("localhost:9092")
        producer._producer = MockProducer()
        event = ObservabilityEvent(
            event_type="metric",
            service="test-svc",
            timestamp="2026-03-31T12:00:00Z",
            payload={"metric_name": "cpu_usage", "value": 75.5},
        )
        result = producer.send_event(event)
        assert result is True
        assert producer.get_stats()["messages_sent"] == 1

    def test_send_multiple_events(self):
        producer = ObservabilityProducer("localhost:9092")
        producer._producer = MockProducer()
        for i in range(5):
            event = ObservabilityEvent(
                event_type="log",
                service=f"svc-{i}",
                timestamp="2026-03-31T12:00:00Z",
                payload={"message": f"Log message {i}"},
            )
            producer.send_event(event)
        assert producer.get_stats()["messages_sent"] == 5


class TestMockProducer:
    """Tests for MockProducer."""

    def test_produce_stores_message(self):
        mock = MockProducer()
        mock.produce(topic="test", key=b"key", value=b"value")
        assert len(mock.messages) == 1
        assert mock.messages[0]["topic"] == "test"

    def test_flush_is_noop(self):
        mock = MockProducer()
        mock.flush()  # Should not raise
