from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
GENERATION_DIR = str(REPO_ROOT / "ml" / "data_generation")
if GENERATION_DIR not in sys.path:
    sys.path.insert(0, GENERATION_DIR)

from export_review_packet import export_packet  # noqa: E402
from generate_dataset import generate  # noqa: E402
from import_human import convert_rows  # noqa: E402
from validate_dataset import validate_records  # noqa: E402


def test_synthetic_dataset_generation_is_grouped_reproducible_and_bounded() -> None:
    records, manifest = generate()
    assert 2500 <= len(records) <= 5000
    assert manifest["counts"]["total"] == len(records)
    assert manifest["counts"]["train"] > 0 and manifest["counts"]["validation"] > 0
    assert manifest["leakage_check"]["passed"] is True
    assert manifest["leakage_check"]["shared_groups"] == []
    assert manifest["counts"]["groups_total"] > 50
    train_groups = {r["group_id"] for r in records if r["split"] == "train"}
    val_groups = {r["group_id"] for r in records if r["split"] == "validation"}
    assert not (train_groups & val_groups)
    assert all(r["provenance"]["synthetic"] is True for r in records)
    assert all(r["provenance"]["human_authored"] is False for r in records)
    assert all(r["provenance"]["human_reviewed"] is False for r in records)
    categories = set(manifest["coverage"]["by_category"])
    assert {"plain", "basket", "twill", "satin", "diamond", "herringbone"} <= categories
    assert {"ambiguous", "conflict", "unsupported"} <= categories
    assert {
        "creative_application",
        "creative_physical",
        "creative_colourway",
        "creative_construction",
        "creative_motif_grid",
        "creative_motif_stripes",
        "creative_motif_checker",
        "creative_motif_diamond",
        "creative_motif_border",
        "creative_panel",
        "creative_limitations",
        "creative_update",
        "creative_ambiguous",
        "creative_conflict",
        "creative_unsupported",
        "creative_unseen",
    } <= categories
    coverage = manifest["coverage"]
    assert set(coverage["creative_fields"]) == {
        "application",
        "physical_dimensions",
        "colourways",
        "motifs",
        "panels",
        "construction",
    }
    assert {"grid", "stripes", "checker", "diamond", "border"} <= set(
        coverage["motif_kinds"]
    )
    assert {"invert", "warp_over", "weft_over", "keep"} <= set(
        coverage["motif_effects"]
    )
    assert coverage["update_records"] == coverage["by_category"]["creative_update"]
    statuses = coverage["by_status"]
    assert statuses["ok"] > 1000
    assert statuses["clarify"] > 0 and statuses["unsupported"] > 0
    assert manifest["split_hashes"]["train"] != manifest["split_hashes"]["validation"]
    assert len(manifest["dataset_hash"]) == 64

    # Non-creative categories stay additive and omit creative documents/targets.
    legacy_categories = {
        "plain",
        "basket",
        "twill",
        "satin",
        "diamond",
        "herringbone",
        "ambiguous",
        "conflict",
        "unsupported",
    }
    creative_fields = {
        "application",
        "physical_dimensions",
        "colourways",
        "motifs",
        "panels",
        "construction",
    }
    legacy_records = [r for r in records if r["category"] in legacy_categories]
    assert legacy_records
    assert all(
        not (creative_fields & set(r["expected_design_spec"])) for r in legacy_records
    )
    assert all(
        not (creative_fields & set(r["model_target"])) for r in legacy_records
    )

    # Multi-turn refinement records keep required fields valid plus update metadata.
    update_records = [r for r in records if r["category"] == "creative_update"]
    assert update_records
    assert all(
        isinstance(r.get("previous_prompt"), str) and r["previous_prompt"].strip()
        for r in update_records
    )
    assert all(
        isinstance(r.get("update_patch"), dict) and r["update_patch"]
        for r in update_records
    )

    # Novel combination category is held out entirely in validation via groups.
    unseen_records = [r for r in records if r["category"] == "creative_unseen"]
    assert unseen_records
    assert all(r["split"] == "validation" for r in unseen_records)
    unseen_groups = {r["group_id"] for r in unseen_records}
    assert not (unseen_groups & train_groups)
    assert unseen_groups <= val_groups

    second_records, second_manifest = generate()
    assert second_manifest["split_hashes"] == manifest["split_hashes"]
    assert [r["prompt_hash"] for r in second_records] == [
        r["prompt_hash"] for r in records
    ]


def test_dataset_validator_enforces_record_and_human_provenance_contracts() -> None:
    records, _manifest = generate()
    sample = [records[0], records[1]]
    report = validate_records(sample)
    assert report["ok"] is True, report["errors"]
    assert report["counts"]["human_authored"] == 0

    creative_records = [
        record for record in records if record["category"].startswith("creative_")
    ]
    assert creative_records
    creative_report = validate_records(creative_records)
    assert creative_report["ok"] is True, creative_report["errors"][:10]
    assert creative_report["counts"]["creative_records"] == len(creative_records)
    assert creative_report["counts"]["creative_update_records"] == sum(
        1 for record in creative_records if record["category"] == "creative_update"
    )
    assert creative_report["counts"]["human_authored"] == 0

    # Creative regex/invariant contracts fail loudly when a payload is tampered with.
    grid_record = next(
        record for record in records if record["category"] == "creative_motif_grid"
    )
    tampered_creative = json.loads(json.dumps(grid_record))
    tampered_creative["expected_design_spec"]["motifs"][0]["id"] = "bad-id"
    tampered_creative["expected_design_spec"]["design_spec_id"] = None
    creative_tamper_report = validate_records([tampered_creative])
    assert creative_tamper_report["ok"] is False
    assert any("regex" in error for error in creative_tamper_report["errors"])

    invalid_palette = json.loads(json.dumps(grid_record))
    invalid_palette["expected_design_spec"]["motifs"][0]["palette"] = {
        "on": "gold"
    }
    palette_report = validate_records([invalid_palette])
    assert palette_report["ok"] is False
    assert any("appear in rows" in error for error in palette_report["errors"])

    update_record = next(
        record for record in records if record["category"] == "creative_update"
    )
    bad_update = {**update_record, "update_patch": {}}
    update_report = validate_records([bad_update])
    assert update_report["ok"] is False
    assert any("update_patch" in error for error in update_report["errors"])

    # Synthetic records cannot pass the human-authored requirement merely by
    # flagging themselves human without author metadata.
    fake_human = {**records[0], "provenance": {**records[0]["provenance"], "human_authored": True}}
    human_report = validate_records([fake_human], require_human_authored=True)
    assert human_report["ok"] is False
    assert any("author_type" in error for error in human_report["errors"])

    tampered = {**records[0], "prompt_hash": "0" * 64}
    tampered_report = validate_records([tampered])
    assert tampered_report["ok"] is False
    assert any("prompt_hash mismatch" in error for error in tampered_report["errors"])
    duplicate_report = validate_records([records[0], records[0]])
    assert duplicate_report["ok"] is False
    assert any("duplicate record_id" in error for error in duplicate_report["errors"])



def test_human_import_requires_explicit_human_provenance_metadata() -> None:
    rows = [
        {
            "prompt": "A plain weave, 2x2.",
            "candidate": {
                "schema_version": "1.0",
                "status": "ok",
                "structure": "plain",
                "repeat": {"warp": 2, "weft": 2},
            },
            "author": "Owner",
            "category": "plain",
            "intent": "human-plain",
        }
    ]
    records = convert_rows(
        rows, mode="human-authored", split="heldout_human", dataset_version="p6-human-v1"
    )
    assert len(records) == 1
    assert records[0]["provenance"]["human_authored"] is True
    assert records[0]["provenance"]["author_type"] == "human"
    report = validate_records(
        records,
        require_human_authored=True,
        expected_splits={"heldout_human"},
    )
    assert report["ok"] is True, report["errors"]
    try:
        convert_rows(
            [{**rows[0], "author": ""}],
            mode="human-authored",
            split="heldout_human",
            dataset_version="p6-human-v1",
        )
    except ValueError as error:
        assert "author" in str(error)
    else:
        raise AssertionError("missing author was accepted")
    try:
        convert_rows(
            rows,
            mode="human-reviewed",
            split="train",
            dataset_version="p6-human-v1",
        )
    except ValueError as error:
        assert "reviewer" in str(error)
    else:
        raise AssertionError("missing reviewer was accepted")



def test_review_packet_is_explicitly_pending_human_review(tmp_path: Path) -> None:
    records, _manifest = generate()
    source = tmp_path / "train.jsonl"
    source.write_text(
        "".join(json.dumps(row) + "\n" for row in records if row["split"] == "train"),
        encoding="utf-8",
    )
    output = tmp_path / "worksheet.jsonl"
    result = export_packet(source, output, target=300)
    assert result["manifest"]["records"] == 300
    assert result["manifest"]["provenance"]["human_reviewed"] is False
    assert result["manifest"]["provenance"]["status"] == "pending_human_review"
    rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 300
    assert all(row["review_status"] == "pending_human_review" for row in rows)
    assert all(row["reviewer_decision"] == "" for row in rows)
