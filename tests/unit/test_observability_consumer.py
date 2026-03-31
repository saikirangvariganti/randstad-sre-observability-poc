"""Unit tests for Kafka observability consumer."""
import json
import sys
import os
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from kafka.consumer.observability_consumer import (
    ConsumerConfig,
    DeadLetterQueue,
    ElasticsearchSink,
    PrometheusRemoteWriteSink,
    ObservabilityConsumer,
)


class TestConsumerConfig:
    """Tests for ConsumerConfig."""

    def test_default_topics(self):
        config = ConsumerConfig(bootstrap_servers="localhost:9092")
        assert "observability-metrics" in config.topics
        assert "observability-logs" in config.topics
        assert "observability-traces" in config.topics

    def test_custom_topics(self):
        config = ConsumerConfig(
            bootstrap_servers="localhost:9092",
            topics=["custom-topic"],
        )
        assert config.topics == ["custom-topic"]

    def test_default_group_id(self):
        config = ConsumerConfig(bootstrap_servers="localhost:9092")
        assert config.group_id == "observability-consumer"


class TestDeadLetterQueue:
    """Tests for DeadLetterQueue."""

    def test_send_to_dlq(self):
        dlq = DeadLetterQueue("test-dlq")
        result = dlq.send({"key": "value"}, "parse error")
        assert result["error"] == "parse error"
        assert result["retry_count"] == 1
        assert dlq.get_pending_count() == 1

    def test_dlq_retry_count_increments(self):
        dlq = DeadLetterQueue("test-dlq")
        msg = {"key": "value", "_retry_count": 2}
        result = dlq.send(msg, "error")
        assert result["retry_count"] == 3

    def test_empty_dlq(self):
        dlq = DeadLetterQueue("test-dlq")
        assert dlq.get_pending_count() == 0


class TestElasticsearchSink:
    """Tests for ElasticsearchSink."""

    def test_write_buffers_event(self):
        sink = ElasticsearchSink("http://localhost:9200")
        result = sink.write({"service": "test", "message": "hello"})
        assert result is True
        assert sink.get_stats()["buffer_size"] == 1

    def test_flush_clears_buffer(self):
        sink = ElasticsearchSink("http://localhost:9200")
        sink.write({"service": "test", "message": "hello"})
        sink.flush()
        assert sink.get_stats()["buffer_size"] == 0
        assert sink.get_stats()["flush_count"] == 1

    def test_flush_empty_buffer(self):
        sink = ElasticsearchSink("http://localhost:9200")
        result = sink.flush()
        assert result is True

    def test_auto_flush_at_bulk_size(self):
        sink = ElasticsearchSink("http://localhost:9200")
        sink.bulk_size = 5
        for i in range(5):
            sink.write({"service": "test", "message": f"msg-{i}"})
        assert sink.get_stats()["buffer_size"] == 0
        assert sink.get_stats()["flush_count"] == 1


class TestPrometheusRemoteWriteSink:
    """Tests for PrometheusRemoteWriteSink."""

    def test_write_valid_metric(self):
        sink = PrometheusRemoteWriteSink("http://localhost:9090/api/v1/write")
        event = {
            "service": "test-svc",
            "environment": "prod",
            "timestamp": "2026-03-31T12:00:00Z",
            "payload": {"metric_name": "cpu_usage", "value": 75.5},
        }
        result = sink.write(event)
        assert result is True
        assert sink.get_stats()["write_count"] == 1

    def test_write_missing_metric_name(self):
        sink = PrometheusRemoteWriteSink("http://localhost:9090/api/v1/write")
        event = {
            "service": "test",
            "payload": {"value": 42},
        }
        result = sink.write(event)
        assert result is False

    def test_write_missing_value(self):
        sink = PrometheusRemoteWriteSink("http://localhost:9090/api/v1/write")
        event = {
            "service": "test",
            "payload": {"metric_name": "requests"},
        }
        result = sink.write(event)
        assert result is False

    def test_flush_clears_buffer(self):
        sink = PrometheusRemoteWriteSink("http://localhost:9090/api/v1/write")
        sink.write({
            "service": "test",
            "payload": {"metric_name": "test", "value": 1},
        })
        result = sink.flush()
        assert result is True
        assert sink.get_stats()["buffer_size"] == 0


class TestObservabilityConsumer:
    """Tests for ObservabilityConsumer."""

    def setup_method(self):
        self.config = ConsumerConfig(bootstrap_servers="localhost:9092")
        self.consumer = ObservabilityConsumer(self.config)

    def test_process_log_message(self):
        msg = json.dumps({
            "event_type": "log",
            "service": "auth",
            "timestamp": "2026-03-31T12:00:00Z",
            "payload": {"message": "Login failed", "level": "ERROR"},
        }).encode("utf-8")
        result = self.consumer.process_message(msg)
        assert result is True
        assert self.consumer.get_stats()["processed"] == 1

    def test_process_metric_message(self):
        msg = json.dumps({
            "event_type": "metric",
            "service": "api",
            "timestamp": "2026-03-31T12:00:00Z",
            "payload": {"metric_name": "http_requests", "value": 100},
        }).encode("utf-8")
        result = self.consumer.process_message(msg)
        assert result is True

    def test_process_trace_message(self):
        msg = json.dumps({
            "event_type": "trace",
            "service": "payments",
            "timestamp": "2026-03-31T12:00:00Z",
            "payload": {"span_id": "s1", "duration_ms": 12.5},
        }).encode("utf-8")
        result = self.consumer.process_message(msg)
        assert result is True

    def test_process_invalid_json(self):
        result = self.consumer.process_message(b"not json")
        assert result is False
        assert self.consumer.get_stats()["errors"] == 1
        assert self.consumer.get_stats()["dlq_pending"] == 1

    def test_process_unknown_event_type(self):
        msg = json.dumps({
            "event_type": "unknown",
            "service": "test",
            "timestamp": "now",
            "payload": {},
        }).encode("utf-8")
        result = self.consumer.process_message(msg)
        assert result is False
        assert self.consumer.get_stats()["dlq_pending"] == 1

    def test_stats_after_mixed_messages(self):
        valid = json.dumps({
            "event_type": "log",
            "service": "test",
            "timestamp": "now",
            "payload": {"message": "ok"},
        }).encode("utf-8")
        invalid = b"bad"
        self.consumer.process_message(valid)
        self.consumer.process_message(invalid)
        self.consumer.process_message(valid)
        stats = self.consumer.get_stats()
        assert stats["processed"] == 2
        assert stats["errors"] == 1
