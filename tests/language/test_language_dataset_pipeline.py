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
    statuses = manifest["coverage"]["by_status"]
    assert statuses["ok"] > 1000
    assert statuses["clarify"] > 0 and statuses["unsupported"] > 0
    assert manifest["split_hashes"]["train"] != manifest["split_hashes"]["validation"]
    assert len(manifest["dataset_hash"]) == 64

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
