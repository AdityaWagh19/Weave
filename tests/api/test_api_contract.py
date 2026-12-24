"""API contracts: routes, error envelope, correlation IDs, bounds, idempotency."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from weave_api.config import Settings
from weave_api.main import create_app

from tests.api.conftest import (
    DEMO_PROMPT,
    MANUAL_TWILL_PROMPT,
    create_design,
    make_settings,
    submit_prompt,
)


def test_health_ready_metrics_and_aliases(client: TestClient) -> None:
    for path in ("/api/v1/health", "/health"):
        response = client.get(path)
        assert response.status_code == 200
        assert response.json()["status"] == "ok"
        assert response.headers["x-request-id"].startswith("req_")
    for path in ("/api/v1/ready", "/ready"):
        response = client.get(path)
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "ok"
        assert body["checks"] == {"database": "ok", "artifact_store": "ok"}
    for path in ("/api/v1/metrics", "/metrics"):
        response = client.get(path)
        assert response.status_code == 200
        body = response.json()
        assert "counters" in body
        assert "status_codes" in body
        assert body["service"] == "weave-api"


def test_correlation_id_generated_and_echoed(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    generated = response.headers["x-request-id"]
    assert generated.startswith("req_")
    assert response.headers["x-correlation-id"] == generated

    response = client.get("/api/v1/health", headers={"X-Request-ID": "trace-abc_123"})
    assert response.status_code == 200
    assert response.headers["x-request-id"] == "trace-abc_123"
    assert response.json()["correlation_id"] == "trace-abc_123"

    # Invalid/unsafe header values are replaced by a generated correlation ID.
    response = client.get("/api/v1/health", headers={"X-Request-ID": "bad id\n"})
    assert response.headers["x-request-id"].startswith("req_")


def test_error_envelope_on_missing_and_malformed_requests(client: TestClient) -> None:
    cases = [
        (client.post("/api/v1/designs", json={}), 400, "REQUEST_INVALID"),
        (client.post("/api/v1/designs", json={"name": "   "}), 400, "REQUEST_INVALID"),
        (
            client.post(
                "/api/v1/designs",
                content=b"{not json",
                headers={"content-type": "application/json"},
            ),
            400,
            "REQUEST_INVALID",
        ),
        (client.get("/api/v1/designs/missing"), 404, "NOT_FOUND"),
        (client.get("/api/v1/artifacts/" + "0" * 64), 404, "NOT_FOUND"),
        (client.get("/api/v1/simulations/missing/state"), 404, "NOT_FOUND"),
        (client.get("/api/v1/operations/missing"), 404, "NOT_FOUND"),
        (client.get("/api/v1/no-such-route"), 404, "NOT_FOUND"),
    ]
    for response, expected_status, expected_code in cases:
        assert response.status_code == expected_status, response.text
        body = response.json()
        assert set(body) == {"error"}
        error = body["error"]
        assert set(error) >= {
            "code",
            "message",
            "stage",
            "details",
            "findings",
            "correlation_id",
        }
        assert error["code"] == expected_code
        assert error["correlation_id"] == response.headers["x-request-id"]
        text = response.text.lower()
        assert "traceback" not in text
        assert "file \"" not in text
        assert "d:\\weave" not in text


def test_response_models_and_openapi(client: TestClient) -> None:
    schema = client.get("/openapi.json")
    assert schema.status_code == 200
    paths = schema.json()["paths"]
    for path in (
        "/api/v1/designs",
        "/api/v1/designs/{design_id}/requests",
        "/api/v1/nlp/interpret",
        "/api/v1/dsl/generate",
        "/api/v1/compiler/compile",
        "/api/v1/patterns/generate",
        "/api/v1/validate",
        "/api/v1/drafts/generate",
        "/api/v1/simulations",
        "/api/v1/simulations/{simulation_id}/state",
        "/api/v1/simulations/{simulation_id}/events",
        "/api/v1/designs/{design_id}/artifacts",
        "/api/v1/artifacts/{digest}",
        "/api/v1/designs/{design_id}/export",
        "/api/v1/operations/{operation_id}",
    ):
        assert path in paths, path


def test_body_and_input_bounds(client: TestClient, settings: Settings) -> None:
    # Oversized raw body (Content-Length) -> structured 413.
    huge = b'{"name":"' + b"a" * (settings.max_body_bytes + 100) + b'"}'
    response = client.post(
        "/api/v1/designs", content=huge, headers={"content-type": "application/json"}
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "REQUEST_TOO_LARGE"
    assert response.headers["x-request-id"]

    design_id = create_design(client)
    # Prompt string bound.
    response = client.post(
        f"/api/v1/designs/{design_id}/requests",
        json={"prompt": "x" * (settings.max_prompt_chars + 1)},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "REQUEST_TOO_LARGE"

    # DSL string bound.
    response = client.post(
        "/api/v1/compiler/compile",
        json={"dsl_source": "a" * (settings.max_dsl_chars + 1)},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "REQUEST_TOO_LARGE"

    # Matrix dimension bound (before core processing).
    big_matrix = [[0] * 257 for _ in range(3)]
    response = client.post(
        "/api/v1/validate",
        json={"scope": "pattern", "pattern": {"matrix": big_matrix, "artifact_hash": "x"}},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "REQUEST_TOO_LARGE"


def test_idempotency_create_request_and_compile(client: TestClient) -> None:
    r1 = client.post(
        "/api/v1/designs",
        json={"name": "Idem Design", "idempotency_key": "design-key-1"},
    )
    r2 = client.post(
        "/api/v1/designs",
        json={"name": "Idem Design", "idempotency_key": "design-key-1"},
    )
    assert r1.status_code == r2.status_code == 201
    assert r1.json()["design_id"] == r2.json()["design_id"]
    design_id = r1.json()["design_id"]
    r3 = client.post(
        "/api/v1/designs",
        json={"name": "Different Name", "idempotency_key": "design-key-1"},
    )
    assert r3.status_code == 409
    assert r3.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"

    q1 = client.post(
        f"/api/v1/designs/{design_id}/requests",
        json={"prompt": DEMO_PROMPT, "idempotency_key": "req-key-1"},
    )
    q2 = client.post(
        f"/api/v1/designs/{design_id}/requests",
        json={"prompt": DEMO_PROMPT, "idempotency_key": "req-key-1"},
    )
    assert q1.status_code == q2.status_code == 200
    assert q1.json()["version_id"] == q2.json()["version_id"]
    versions = client.get(f"/api/v1/designs/{design_id}/versions").json()
    assert versions["count"] == 1
    q3 = client.post(
        f"/api/v1/designs/{design_id}/requests",
        json={"prompt": "A plain weave, 2 by 2.", "idempotency_key": "req-key-1"},
    )
    assert q3.status_code == 409

    # Header idempotency key also accepted.
    q4 = client.post(
        f"/api/v1/designs/{design_id}/requests",
        json={"prompt": "A plain weave, 2 by 2."},
        headers={"Idempotency-Key": "req-key-header"},
    )
    q5 = client.post(
        f"/api/v1/designs/{design_id}/requests",
        json={"prompt": "A plain weave, 2 by 2."},
        headers={"Idempotency-Key": "req-key-header"},
    )
    assert q4.json()["version_id"] == q5.json()["version_id"]

    # Compile idempotency (no duplicate records/artifacts).
    interp = client.post("/api/v1/nlp/interpret", json={"prompt": MANUAL_TWILL_PROMPT}).json()
    dsl = client.post("/api/v1/dsl/generate", json={"design_spec": interp["design_spec"]}).json()[
        "dsl_source"
    ]
    c1 = client.post(
        "/api/v1/compiler/compile",
        json={"dsl_source": dsl, "idempotency_key": "compile-key-1"},
    )
    c2 = client.post(
        "/api/v1/compiler/compile",
        json={"dsl_source": dsl, "idempotency_key": "compile-key-1"},
    )
    assert c1.status_code == c2.status_code == 200
    assert c1.json()["ir_hash"] == c2.json()["ir_hash"]
    assert c1.json()["compilation_id"] == c2.json()["compilation_id"]
    c3 = client.post(
        "/api/v1/compiler/compile",
        json={"dsl_source": "weave v version 1.0 {}", "idempotency_key": "compile-key-1"},
    )
    assert c3.status_code == 409


def test_async_operation_envelope(client: TestClient) -> None:
    design_id = create_design(client)
    response = client.post(
        f"/api/v1/designs/{design_id}/requests",
        json={"prompt": DEMO_PROMPT, "async": True, "idempotency_key": "async-key-1"},
    )
    assert response.status_code == 202
    operation = response.json()
    assert operation["operation_id"].startswith("op_")
    assert operation["kind"] == "design_request"
    assert operation["status"] == "completed"
    assert operation["result_ref"].startswith("ver_")
    assert response.headers["location"] == f"/api/v1/operations/{operation['operation_id']}"

    fetched = client.get(f"/api/v1/operations/{operation['operation_id']}")
    assert fetched.status_code == 200
    body = fetched.json()
    assert body["status"] == "completed"
    assert body["progress"] == 100
    assert body["result"]["version_id"] == body["result_ref"]
    assert body["result"]["status"] == "ok"

    listing = client.get("/api/v1/operations")
    assert listing.status_code == 200
    assert any(
        item["operation_id"] == operation["operation_id"]
        for item in listing.json()["operations"]
    )


def test_rate_limit_on_nlp_and_simulation(tmp_path: Path) -> None:
    settings = make_settings(
        tmp_path,
        rate_limit_requests=1000,
        rate_limit_nlp_requests=3,
        rate_limit_simulation_requests=1,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        # One NLP call creates the design run (consumes 1 of 3 tokens).
        design_id = create_design(client)
        run = submit_prompt(client, design_id, DEMO_PROMPT)
        for _ in range(2):
            response = client.post(
                "/api/v1/nlp/interpret", json={"prompt": "A plain weave, 2 by 2."}
            )
            assert response.status_code == 200
        limited = client.post(
            "/api/v1/nlp/interpret", json={"prompt": "A plain weave, 2 by 2."}
        )
        assert limited.status_code == 429
        error = limited.json()["error"]
        assert error["code"] == "RATE_LIMITED"
        assert error["stage"] == "nlp"
        assert "retry-after" in limited.headers
        assert error["correlation_id"] == limited.headers["x-request-id"]

        # Simulation bucket is separate and configurable.
        draft = run["draft"]
        first = client.post("/api/v1/simulations", json={"draft": draft})
        assert first.status_code == 201
        second = client.post("/api/v1/simulations", json={"draft": draft})
        assert second.status_code == 429
        assert second.json()["error"]["code"] == "RATE_LIMITED"


def test_cors_localhost_defaults(client: TestClient) -> None:
    response = client.options(
        "/api/v1/designs",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,x-request-id",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
    # Unknown origins are not granted CORS access.
    response = client.options(
        "/api/v1/designs",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert response.headers.get("access-control-allow-origin") is None
