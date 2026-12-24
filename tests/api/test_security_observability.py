"""Logging redaction, correlation IDs, error safety and route behavior checks."""

from __future__ import annotations

import json
import logging

from fastapi.testclient import TestClient
from weave_api.context import correlation_id_var
from weave_api.logging_config import JsonLogFormatter

from tests.api.conftest import DEMO_PROMPT, create_design, create_design_with_run

SECRET_MARKER = "SECRET_PROMPT_MARKER_9f3a2b"


def test_logs_have_correlation_id_and_do_not_log_prompt(
    client: TestClient, caplog
) -> None:
    caplog.set_level(logging.INFO, logger="weave_api")
    design_id = create_design(client, "Log Test")
    prompt = f"{DEMO_PROMPT} {SECRET_MARKER}"
    response = client.post(f"/api/v1/designs/{design_id}/requests", json={"prompt": prompt})
    assert response.status_code == 200
    records = [r for r in caplog.records if r.name.startswith("weave_api")]
    assert records
    for record in records:
        assert SECRET_MARKER not in record.getMessage()
        assert SECRET_MARKER not in str(getattr(record, "args", ""))
    request_records = [r for r in records if r.getMessage() == "http_request"]
    assert request_records
    assert any(
        getattr(r, "correlation_id", None) == response.headers["x-request-id"]
        for r in request_records
    )
    # Structured JSON formatter produces valid JSON with correlation and no prompt.
    formatter = JsonLogFormatter()
    token = correlation_id_var.set("trace-log-test")
    try:
        record = logging.LogRecord(
            "weave_api.request",
            logging.INFO,
            __file__,
            1,
            "http_request",
            (),
            None,
        )
        record.correlation_id = "trace-log-test"
        record.method = "POST"
        record.path = "/api/v1/designs"
        record.status_code = 201
        record.duration_ms = 1.25
        line = formatter.format(record)
        parsed = json.loads(line)
        assert parsed["correlation_id"] == "trace-log-test"
        assert parsed["message"] == "http_request"
        assert parsed["status_code"] == 201
        assert SECRET_MARKER not in line
    finally:
        correlation_id_var.reset(token)


def test_validation_error_redacts_inputs_and_keeps_correlation(
    client: TestClient,
) -> None:
    design_id = create_design(client)
    response = client.post(
        f"/api/v1/designs/{design_id}/requests",
        json={"prompt": 12345, "unknown_secret": SECRET_MARKER},
    )
    assert response.status_code == 400
    assert SECRET_MARKER not in response.text
    error = response.json()["error"]
    assert error["code"] == "REQUEST_INVALID"
    assert error["correlation_id"] == response.headers["x-request-id"]
    assert "value" not in error["details"]["errors"][0]
    assert "<" not in response.text or "input" in response.text


def test_no_stack_trace_or_internal_path_in_errors(client: TestClient, settings) -> None:
    # Force an integrity error via artifact tamper and ensure no path leak.
    _design_id, run = create_design_with_run(client)
    digest = run["artifacts"][0]["hash"]
    path = settings.artifact_root / "sha256" / digest[:2] / digest[2:4] / digest
    path.write_bytes(b"bad")
    response = client.get(f"/api/v1/artifacts/{digest}")
    assert response.status_code == 500
    text = response.text
    assert "Traceback" not in text
    assert str(settings.artifact_root) not in text
    assert "sha256" not in text.lower()
    error = response.json()["error"]
    assert error["code"] == "ARTIFACT_INTEGRITY_ERROR"
    assert error["correlation_id"] == response.headers["x-request-id"]
    # 500 response must not include exception class/message internals.
    assert "error_type" not in error["details"]


def test_health_reports_503_when_dependency_unavailable(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setattr(client.app.state.db, "health_check", lambda: False)
    response = client.get("/api/v1/ready")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unavailable"
    assert body["checks"]["database"] == "unavailable"
    assert body["error"]["code"] == "DEPENDENCY_DATABASE"
    assert body["error"]["correlation_id"] == response.headers["x-request-id"]
    # Liveness remains independent of readiness checks.
    assert client.get("/api/v1/health").status_code == 200
