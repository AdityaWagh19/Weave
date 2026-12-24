"""Shared fixtures for the WEAVE API test suite."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from weave_api.config import Settings
from weave_api.main import create_app

DEMO_PROMPT = (
    "I'm making a lightweight cotton scarf in plain weave with a 4x4 repeat and "
    "dimensions of 16x16, 18 cm wide and 160 cm long. Add a horizontal stripes "
    "motif with an invert effect, and give it a fringe finish."
)
SMALL_DEMO_PROMPT = (
    "I'm making a lightweight cotton scarf in plain weave with a 4x4 repeat and "
    "dimensions of 8x8, 18 cm wide and 160 cm long. Add a horizontal stripes "
    "motif with an invert effect, and give it a fringe finish."
)
FAIL_PROMPT = "A 2/2 twill, 4x4, with max warp float 1."
CLARIFY_PROMPT = "A twill."
UNSUPPORTED_PROMPT = "Waffle weave."
MANUAL_TWILL_PROMPT = "A 2/2 twill, 4 by 4, with a step of 1."


def make_settings(tmp_path: Path, **overrides: Any) -> Settings:
    base = Settings(
        database_url=f"sqlite:///{(tmp_path / 'weave-test.db').as_posix()}",
        artifact_root=tmp_path / "artifacts",
        environment="test",
        log_level="WARNING",
        log_json=False,
        rate_limit_requests=100_000,
        rate_limit_window_seconds=60.0,
        ws_poll_seconds=0.02,
        ws_heartbeat_seconds=5.0,
    )
    return base.with_overrides(**overrides) if overrides else base


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    return make_settings(tmp_path)


@pytest.fixture()
def app(settings: Settings) -> Any:
    return create_app(settings)


@pytest.fixture()
def client(app: Any) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


def create_design(client: TestClient, name: str = "Test Design") -> str:
    response = client.post("/api/v1/designs", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()["design_id"]


def submit_prompt(client: TestClient, design_id: str, prompt: str, **extra: Any) -> dict[str, Any]:
    response = client.post(
        f"/api/v1/designs/{design_id}/requests", json={"prompt": prompt, **extra}
    )
    assert response.status_code == 200, response.text
    return response.json()


def create_design_with_run(
    client: TestClient, prompt: str = SMALL_DEMO_PROMPT
) -> tuple[str, dict[str, Any]]:
    design_id = create_design(client)
    return design_id, submit_prompt(client, design_id, prompt)
