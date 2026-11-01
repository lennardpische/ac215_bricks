"""Logging format, request ids, trace correlation and /metrics."""

import io
import json
import logging

import pytest
from fastapi.testclient import TestClient

from api_service import observability as obs
from api_service.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    return TestClient(app)


@pytest.fixture
def captured(monkeypatch):
    """Every JSON line the app logs during the test, parsed."""
    monkeypatch.setenv("LOG_FORMAT", "json")
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(obs.CloudLoggingFormatter())
    root = logging.getLogger()
    root.addHandler(handler)
    old = root.level
    root.setLevel(logging.INFO)
    yield lambda: [json.loads(line) for line in stream.getvalue().splitlines() if line.strip()]
    root.removeHandler(handler)
    root.setLevel(old)


def test_request_id_is_generated_and_echoed(client):
    r = client.get("/api/v1/models")
    assert len(r.headers["x-request-id"]) == 32
    assert client.get("/health", headers={"X-Request-ID": "abc-123"}).headers["x-request-id"] == "abc-123"


def test_request_log_line_has_cloud_logging_fields(client, captured, monkeypatch):
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "ac215-bricks")
    client.get("/api/outputs/latest/giza", headers={"X-Request-ID": "rid-1", "X-Cloud-Trace-Context": "105445aa7843bc8bf206b12000100000/1;o=1",
                                                    "User-Agent": "pytest"})
    lines = [e for e in captured() if e.get("event") == "request"]
    assert len(lines) == 1
    e = lines[0]
    assert e["severity"] == "WARNING"              # a 404
    assert e["message"].startswith("GET /api/outputs/latest/giza 404")
    assert e["request_id"] == "rid-1"
    assert e["route"] == "/api/outputs/{run_id}/{building}"
    assert e["logging.googleapis.com/trace"] == "projects/ac215-bricks/traces/105445aa7843bc8bf206b12000100000"
    assert e["logging.googleapis.com/spanId"] == "1"
    h = e["httpRequest"]
    assert (h["requestMethod"], h["requestUrl"], h["status"], h["userAgent"]) == ("GET", "/api/outputs/latest/giza", 404, "pytest")
    assert h["latency"].endswith("s") and float(h["latency"][:-1]) >= 0
    assert isinstance(e["latency_ms"], float)


def test_traceparent_is_used_without_cloud_header(client, captured, monkeypatch):
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.delenv("GCP_PROJECT_ID", raising=False)
    client.get("/api/v1/models", headers={"traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"})
    e = [e for e in captured() if e.get("event") == "request"][0]
    assert e["severity"] == "INFO"
    assert e["logging.googleapis.com/trace"] == "4bf92f3577b34da6a3ce929d0e0e4736"


def test_health_is_not_logged_when_ok(client, captured):
    client.get("/health")
    assert not [e for e in captured() if e.get("event") == "request"]


def test_formatter_writes_exceptions_as_stack_trace():
    try:
        raise ValueError("bad")
    except ValueError:
        import sys
        rec = logging.LogRecord("x", logging.ERROR, __file__, 1, "failed %s", ("here",), sys.exc_info())
    e = json.loads(obs.CloudLoggingFormatter().format(rec))
    assert (e["severity"], e["message"]) == ("ERROR", "failed here")
    assert "ValueError: bad" in e["stack_trace"]


def _value(text: str, line_prefix: str) -> float:
    for line in text.splitlines():
        if line.startswith(line_prefix):
            return float(line.rsplit(" ", 1)[1])
    return 0.0


def test_metrics_count_requests_latency_and_errors(client):
    before = client.get("/metrics").text
    client.get("/api/v1/models")
    client.get("/api/outputs/latest/giza/secrets.json")        # 400
    after = client.get("/metrics")
    assert after.status_code == 200 and after.headers["content-type"].startswith("text/plain")
    text = after.text
    key = 'brickedup_http_requests_total{method="GET",route="/api/v1/models",status="200"}'
    assert _value(text, key) == _value(before, key) + 1
    assert 'brickedup_http_request_duration_seconds_bucket{le="0.005",method="GET",route="/api/v1/models"}' in text
    err = 'brickedup_http_errors_total{kind="client_error",route="/api/outputs/{run_id}/{building}/{name}"}'
    assert _value(text, err) == _value(before, err) + 1
    assert "/metrics" not in "".join(l for l in text.splitlines() if l.startswith("brickedup_http_requests_total"))


def test_unhandled_exception_is_counted_and_logged(client, captured, monkeypatch):
    from api_service import main

    def boom():
        raise RuntimeError("catalogue exploded")
    monkeypatch.setattr(main.catalog, "buildings", boom)
    before = client.get("/metrics").text
    r = TestClient(app, raise_server_exceptions=False).get("/api/buildings")
    assert r.status_code == 500
    key = 'brickedup_http_errors_total{kind="exception",route="/api/buildings"}'
    assert _value(client.get("/metrics").text, key) == _value(before, key) + 1
    e = [e for e in captured() if e.get("event") == "request"][-1]
    assert e["severity"] == "ERROR" and "catalogue exploded" in e["stack_trace"]


def test_predict_failures_are_counted_by_outcome(client, monkeypatch):
    monkeypatch.setenv("PROGRAM_MAX_BYTES", "10")
    key = 'brickedup_program_rejected_total{reason="too_large"}'
    before = _value(client.get("/metrics").text, key)
    assert client.post("/api/v1/predict", json={"program": "x" * 100}).status_code == 413
    text = client.get("/metrics").text
    assert _value(text, key) == before + 1
    assert _value(text, 'brickedup_predictions_total{engine="massing",mode="program",outcome="rejected"}') >= 1
