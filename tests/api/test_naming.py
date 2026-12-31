"""Design display-name derivation and persistence tests."""

from __future__ import annotations

from fastapi.testclient import TestClient
from weave_api.naming import (
    derived_design_name,
    effective_design_name,
    is_auto_name,
)

from tests.api.conftest import create_design, submit_prompt


def test_derived_names_prefer_spec_product_and_structure() -> None:
    spec = {
        "structure": "twill",
        "variant": "2/2",
        "application": {"product": "scarf"},
    }
    assert derived_design_name(spec, "Design a scarf in 2/2 twill.") == "Scarf · 2/2 twill"
    plain = {
        "structure": "plain",
        "variant": "plain",
        "application": {"product": "placemat"},
    }
    expected = "Placemat · Plain weave"
    assert derived_design_name(plain, "Design a placemat in plain weave.") == expected
    assert (
        derived_design_name(
            {"structure": "plain", "application": {"product": "plain weave cloth"}},
            "Design a plain weave cloth.",
        )
        == "Plain weave cloth"
    )


def test_derived_names_never_use_raw_prompts_or_structure_only() -> None:
    assert derived_design_name(None, "Make me something nice.", "clarify") == "Details needed"
    assert (
        derived_design_name(None, "Weave a waffle weave bath towel in cream cotton.", "unsupported")
        == "Waffle weave bath towel"
    )
    assert (
        derived_design_name(
            {"structure": "twill", "variant": "2/2"},
            "A cotton 2/2 twill, 8 by 8, with symmetry vertical.",
            "failed",
        )
        == "Needs changes"
    )


def test_effective_names_normalize_legacy_rows_but_keep_curated_names() -> None:
    assert (
        effective_design_name(
            "Soft table cloth in a warm color",
            None,
            "Weave a soft table cloth in a warm color.",
            "clarify",
        )
        == "Soft table cloth"
    )
    assert (
        effective_design_name(
            "Scarf · 2/2 twill",
            {"structure": "plain", "application": {"product": "throw"}},
            "Design a throw in plain weave.",
            "ok",
        )
        == "Throw · Plain weave"
    )
    assert (
        effective_design_name(
            "Demo Scarf",
            {"structure": "twill", "variant": "2/2", "application": {"product": "scarf"}},
            "Design a scarf in 2/2 twill.",
            "ok",
        )
        == "Demo Scarf"
    )
    assert is_auto_name("Untitled design", "Make me something nice.")
    assert not is_auto_name("Navy & cream twill scarf")


def test_run_updates_auto_managed_design_name_and_list_exposes_display_name(
    client: TestClient,
) -> None:
    design_id = create_design(client, "Design a scarf in 2/2 twill 8x8, colors navy and cream.")
    run = submit_prompt(
        client,
        design_id,
        "Design a scarf in 2/2 twill 8x8, colors navy and cream.",
    )
    assert run["display_name"] == "Scarf · 2/2 twill"
    detail = client.get(f"/api/v1/designs/{design_id}").json()
    assert detail["design"]["name"] == "Scarf · 2/2 twill"
    assert detail["design"]["display_name"] == "Scarf · 2/2 twill"
    listing = client.get("/api/v1/designs").json()
    row = next(item for item in listing["designs"] if item["id"] == design_id)
    assert row["name"] == "Scarf · 2/2 twill"
    assert row["display_name"] == "Scarf · 2/2 twill"
