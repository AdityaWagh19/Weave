from __future__ import annotations

import copy
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pytest
from weave_compiler import compile_source
from weave_domain.canonical import canonical_json, sha256_hex
from weave_language import DesignSpec, DesignSpecStatus, emit_dsl
from weave_language.model_contract import (
    candidate_roundtrip_matches,
    model_target_from_spec,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
GENERATION_DIR = str(REPO_ROOT / "ml" / "data_generation")
if GENERATION_DIR not in sys.path:
    sys.path.insert(0, GENERATION_DIR)

import generate_creative_v2 as gen  # noqa: E402
import validate_dataset as validator  # noqa: E402

CREATIVE_FIELDS = {
    "application",
    "physical_dimensions",
    "colourways",
    "motifs",
    "panels",
    "construction",
}
LEGACY_CATEGORIES = {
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
ALL_CATEGORIES = LEGACY_CATEGORIES | {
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
    "creative_multi_panel",
    "creative_multi_motif",
    "creative_limitations",
    "creative_rich_combined",
    "creative_update",
    "creative_unseen",
    "creative_ambiguous",
    "creative_conflict",
    "creative_unsupported",
}
MANIFEST_PATH = (
    REPO_ROOT / "ml" / "data_generation" / "manifests" / "p6-creative-v2.manifest.json"
)
INDEPENDENT_MANIFEST_PATH = (
    REPO_ROOT
    / "ml"
    / "data_generation"
    / "manifests"
    / "p6-creative-independent-v1.manifest.json"
)


def _load_manifest(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def _assert_record_compiles_and_roundtrips(
    records: list[dict[str, object]],
    *,
    compile_cache: dict[str, bool] | None = None,
) -> None:
    if compile_cache is None:
        compile_cache = {}
    for record in records:
        document = record["expected_design_spec"]
        assert isinstance(document, dict)
        spec = DesignSpec.from_document(document)
        assert spec.verify() is True
        assert model_target_from_spec(spec) == record["model_target"]
        assert candidate_roundtrip_matches(spec) is True
        if spec.status == DesignSpecStatus.OK:
            source = emit_dsl(spec)
            assert source == record["target_dsl"]
            if source not in compile_cache:
                compiled = compile_source(source)
                compile_cache[source] = compiled.ok
            assert compile_cache[source] is True
        else:
            assert record["target_dsl"] is None


@pytest.fixture(scope="module")
def subset_dataset() -> tuple[list[dict[str, object]], dict[str, object]]:
    return gen.generate_creative_v2(seed=gen.DEFAULT_SEED, max_groups=100)


@pytest.fixture(scope="module")
def full_dataset() -> tuple[list[dict[str, object]], dict[str, object]]:
    return gen.generate_creative_v2(seed=gen.DEFAULT_SEED)


@pytest.fixture(scope="module")
def independent_dataset() -> tuple[list[dict[str, object]], dict[str, object]]:
    return gen.generate_creative_independent_v1(seed=gen.DEFAULT_SEED)


def test_creative_v2_fast_subset_is_deterministic_grouped_and_valid(
    subset_dataset: tuple[list[dict[str, object]], dict[str, object]],
) -> None:
    records, manifest = subset_dataset
    assert manifest["counts"]["groups_total"] == 100
    assert 300 <= len(records) <= 900
    assert set(manifest["coverage"]["by_category"]) == ALL_CATEGORIES
    assert manifest["counts"]["train"] > 0 and manifest["counts"]["validation"] > 0
    assert manifest["leakage_check"]["passed"] is True
    assert manifest["leakage_check"]["shared_groups"] == []

    # Deterministic across seed/max_groups and the limit alias.
    second_records, second_manifest = gen.generate_creative_v2(
        seed=gen.DEFAULT_SEED, max_groups=100
    )
    limit_records, limit_manifest = gen.generate_creative_v2(
        seed=gen.DEFAULT_SEED, limit=100
    )
    for other_records, other_manifest in (
        (second_records, second_manifest),
        (limit_records, limit_manifest),
    ):
        assert other_manifest["split_hashes"] == manifest["split_hashes"]
        assert other_manifest["dataset_hash"] == manifest["dataset_hash"]
        assert [r["prompt_hash"] for r in other_records] == [
            r["prompt_hash"] for r in records
        ]

    # Prompt/record uniqueness and 4-8 genuinely varied styles per group.
    assert len({r["record_id"] for r in records}) == len(records)
    assert len({r["prompt"] for r in records}) == len(records)
    assert len({r["prompt_hash"] for r in records}) == len(records)
    by_group: dict[str, list[dict[str, object]]] = defaultdict(list)
    for record in records:
        by_group[str(record["group_id"])].append(record)
    for group_id, group_rows in by_group.items():
        assert len(group_rows) >= 4, group_id
        assert len(group_rows) <= 8, group_id
        assert len({r["prompt"] for r in group_rows}) == len(group_rows)
        assert len({r["prompt_style"] for r in group_rows}) >= 4
        assert len({r["template_family"] for r in group_rows}) == len(group_rows)
        assert len({r["split"] for r in group_rows}) == 1
        assert len({r["category"] for r in group_rows}) == 1
        target_hashes = {
            sha256_hex({"target": r["expected_design_spec"]}) for r in group_rows
        }
        assert len(target_hashes) == 1

    train_groups = {r["group_id"] for r in records if r["split"] == "train"}
    val_groups = {r["group_id"] for r in records if r["split"] == "validation"}
    assert not (train_groups & val_groups)

    # Provenance is explicitly synthetic and never human-acceptance eligible.
    for record in records:
        provenance = record["provenance"]
        assert provenance["synthetic"] is True
        assert provenance["ai_authored"] is True
        assert provenance["human_authored"] is False
        assert provenance["human_reviewed"] is False
        assert provenance["acceptance_eligible_human_heldout"] is False
        assert record["dataset_version"] == "p6-creative-v2"
        category = str(record["category"])
        expected = record["expected_design_spec"]
        target = record["model_target"]
        if category in LEGACY_CATEGORIES:
            assert not (CREATIVE_FIELDS & set(expected))
            assert not (CREATIVE_FIELDS & set(target))
        else:
            assert CREATIVE_FIELDS & set(expected)

    # Update prompts are self-contained and carry previous_prompt/update_patch.
    updates = [r for r in records if r["category"] == "creative_update"]
    assert updates
    for record in updates:
        previous = record["previous_prompt"]
        patch = record["update_patch"]
        assert isinstance(previous, str) and previous.strip()
        assert isinstance(patch, dict) and patch
        assert previous.strip() in str(record["prompt"])
        assert len(str(record["prompt"])) > len(previous) + 20
    for record in records:
        if record["category"] != "creative_update":
            assert "previous_prompt" not in record
            assert "update_patch" not in record

    report = validator.validate_v2_records(records)
    assert report["ok"] is True, report["errors"][:10]
    assert report["counts"]["synthetic_provenance_records"] == len(records)
    _assert_record_compiles_and_roundtrips(records)


def test_creative_v2_full_generation_matches_committed_manifest_and_compiles_every_record(
    full_dataset: tuple[list[dict[str, object]], dict[str, object]],
) -> None:
    records, manifest = full_dataset
    committed = _load_manifest(MANIFEST_PATH)
    assert committed["dataset_version"] == "p6-creative-v2"
    assert committed["manifest_type"] == "p6_dataset_manifest"
    for key in (
        "counts",
        "coverage",
        "split_hashes",
        "dataset_hash",
        "training_stream",
        "leakage_check",
        "provenance",
    ):
        assert committed[key] == manifest[key], f"committed manifest {key} drifted"
    assert set(committed["file_hashes"]) == {
        "all.jsonl",
        "train-stream.jsonl",
        "train.jsonl",
        "validation.jsonl",
    }
    for name, digest in committed["file_hashes"].items():
        assert isinstance(digest, str) and len(digest) == 64, name
    for name, digest in committed["file_sha256"].items():
        assert isinstance(digest, str) and len(digest) == 64, name
    manifest_check = validator.validate_manifest(MANIFEST_PATH, require_files=False)
    assert manifest_check["ok"] is True, manifest_check["errors"]

    # Scale, split ratio and group disjointness.
    total = manifest["counts"]["total"]
    assert 12000 <= total <= 20000
    assert manifest["counts"]["groups_total"] >= 1000
    assert manifest["coverage"]["unique_specs"] >= 1000
    assert len(records) == total
    assert manifest["counts"]["train"] + manifest["counts"]["validation"] == total
    validation_ratio = manifest["counts"]["validation"] / total
    assert 0.08 <= validation_ratio <= 0.13
    train_groups = {r["group_id"] for r in records if r["split"] == "train"}
    val_groups = {r["group_id"] for r in records if r["split"] == "validation"}
    assert not (train_groups & val_groups)
    assert manifest["leakage_check"] == {"shared_groups": [], "passed": True}
    assert manifest["split_hashes"]["train"] != manifest["split_hashes"]["validation"]
    assert len(manifest["dataset_hash"]) == 64
    assert len(manifest["split_hashes"]["train"]) == 64
    assert len(manifest["split_hashes"]["validation"]) == 64

    coverage = manifest["coverage"]
    creative_records = manifest["counts"]["creative_records"]
    assert creative_records >= total * 0.60
    assert creative_records >= 10000
    assert manifest["counts"]["legacy_records"] == total - creative_records
    statuses = coverage["by_status"]
    assert statuses["ok"] > 10000
    assert statuses["clarify"] > 500
    assert statuses["unsupported"] > 500
    assert set(coverage["by_category"]) == ALL_CATEGORIES
    # Balanced category quotas for primary structures and creative categories.
    for category in (
        "plain",
        "basket",
        "twill",
        "satin",
        "diamond",
        "herringbone",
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
        "creative_multi_panel",
        "creative_multi_motif",
        "creative_limitations",
        "creative_update",
    ):
        assert coverage["by_category"][category] >= 250, category
    for family in (
        "plain:plain",
        "basket:2/2",
        "twill:2/2",
        "twill:2/1",
        "twill:3/1",
        "satin:5-end",
        "satin:8-end",
        "diamond:2/2",
        "diamond:2/1",
        "diamond:3/1",
        "herringbone:2/2",
        "herringbone:2/1",
        "herringbone:3/1",
    ):
        assert coverage["by_family_variant"][family] > 0, family

    # Legacy feature coverage reported in the manifest.
    legacy = coverage["legacy_features"]
    assert legacy["legacy_records_omit_creative_fields"] is True
    assert set(legacy["yarn_fields"]) == {
        "material",
        "colours",
        "colour_repeat",
        "repeat_sequence",
        "density",
    }
    assert all(value > 0 for value in legacy["yarn_fields"].values())
    assert set(legacy["yarn_materials"]) == {
        "cotton",
        "linen",
        "wool",
        "silk",
        "bamboo",
        "hemp",
    }
    assert all(value > 0 for value in legacy["yarn_materials"].values())
    assert set(legacy["constraint_fields"]) == {
        "max_float_warp",
        "max_float_weft",
        "symmetry",
        "require_periodic_repeat",
        "max_shafts",
        "max_treadles",
    }
    assert set(legacy["constraint_symmetry_values"]) == {
        "none",
        "vertical",
        "horizontal",
        "both",
        "point",
    }
    assert set(legacy["constraint_periodic_values"]) == {"true", "false"}
    assert legacy["dimensions_records"] > 0
    assert set(legacy["transformation_operations"]) == {
        "tile",
        "mirror",
        "rotate",
        "reverse",
        "offset",
    }
    assert legacy["transformation_records"] > 0
    assert legacy["loom_target_records"] > 0
    assert set(legacy["loom_target_fields"]) == {
        "profile",
        "shafts",
        "treadles",
        "heddle_capacity",
        "reed_width_cm",
        "max_picks",
        "max_repeat",
        "supports_direct_lift_plan",
        "supports_treadle_tie_up",
    }
    assert set(legacy["unsupported_item_classes"]) >= {
        "structure_term",
        "variant",
        "twill_step",
        "repeat_exceeds_max",
    }
    assert coverage["colour_formats"]["hex_colour_records"] > 0
    assert coverage["colour_formats"]["named_colour_records"] > 0

    # Creative field and combinatorial coverage.
    assert set(coverage["creative_fields"]) == CREATIVE_FIELDS
    assert all(value > 0 for value in coverage["creative_fields"].values())
    assert coverage["distinct_products"] >= 20
    assert coverage["distinct_uses"] >= 15
    assert coverage["distinct_styles"] >= 15
    assert coverage["multi_colourway_records"] > 0
    assert set(coverage["motif_kinds"]) == {
        "grid",
        "stripes",
        "checker",
        "diamond",
        "border",
    }
    assert set(coverage["motif_effects"]) == {
        "invert",
        "warp_over",
        "weft_over",
        "keep",
    }
    kind_effect = coverage["motif_kind_effect"]
    assert len(kind_effect) == 20
    assert all(value > 0 for value in kind_effect.values())
    assert min(kind_effect.values()) >= 100
    assert coverage["motif_palette"]["with_palette"] > 0
    assert coverage["motif_palette"]["without_palette"] > 0
    assert coverage["multi_motif_records"] >= 1000
    assert coverage["multi_panel_records"] >= 1000
    assert coverage["single_panel_records"] > 0
    assert coverage["overlapping_panel_records"] > 0
    assert coverage["panel_tile"]["tile_true"] > 0
    assert coverage["panel_tile"]["tile_false"] > 0
    assert coverage["panel_labels"]["with_label"] > 0
    assert coverage["panel_labels"]["no_label"] > 0
    assert set(coverage["panel_region_patterns"]) == {
        "covered",
        "partial_out_of_bounds",
        "out_of_bounds",
        "motif_clipped",
    }
    assert coverage["panel_limitation_records"] > 0
    assert set(coverage["construction_fields"]) == {
        "finish",
        "join",
        "layers",
        "notes",
    }
    assert all(value > 0 for value in coverage["construction_fields"].values())

    # Update coverage and patch-field distribution.
    assert coverage["update_records"] >= 500
    assert coverage["previous_prompt_records"] == coverage["update_records"]
    assert coverage["self_contained_update_prompts"] == coverage["update_records"]
    patch_fields = coverage["update_patch_fields"]
    for field in (
        "application.style",
        "application.use",
        "application.product",
        "physical_dimensions.width_cm",
        "physical_dimensions.length_cm",
        "colourways",
        "colourways.add",
        "colourways.remove",
        "motifs[0].effect",
        "motifs[0].kind",
        "motifs[0].direction",
        "motifs[0].cell",
        "motifs[0].period",
        "motifs[0].margin",
        "motifs[0].palette",
        "motifs[0].rows",
        "motifs[0].width",
        "motifs[0].height",
        "panels[0].region",
        "panels[0].tile",
        "panels[0].label",
        "construction.finish",
        "construction.join",
        "construction.layers",
        "construction.notes",
        "motifs.add",
        "motifs.remove",
        "panels.add",
        "panels.remove",
    ):
        assert patch_fields.get(field, 0) > 0, field
    assert set(coverage["update_change_kinds"]) == {"add", "change", "remove"}

    # Prompt template diversity and length stats.
    diversity = coverage["prompt_template_diversity"]
    assert diversity["unique_prompts"] == total
    assert diversity["unique_prompt_hashes"] == total
    assert diversity["distinct_template_families"] >= 100
    assert diversity["distinct_prompt_styles"] == 8
    assert diversity["prompts_per_group"]["min"] >= 4
    assert diversity["prompts_per_group"]["max"] <= 8
    assert 5.0 <= float(diversity["prompts_per_group"]["mean"]) <= 7.0
    stats = diversity["prompt_length"]
    assert stats["min_chars"] > 10
    assert stats["max_chars"] > 400
    assert stats["p50_chars"] > 50
    assert stats["p95_chars"] >= stats["p50_chars"]

    # Validation split coverage: every category has enough records for metrics,
    # and unseen combinations are held out entirely into validation.
    val_categories = coverage["by_split_category"]["validation"]
    assert set(val_categories) == ALL_CATEGORIES
    assert min(val_categories.values()) >= 20
    assert coverage["by_split_category"]["train"].keys() == ALL_CATEGORIES - {
        "creative_unseen"
    }
    unseen_records = [r for r in records if r["category"] == "creative_unseen"]
    assert unseen_records
    assert all(r["split"] == "validation" for r in unseen_records)
    unseen_groups = {r["group_id"] for r in unseen_records}
    assert not (unseen_groups & train_groups)
    assert coverage["groups"]["unseen_validation_groups"] == len(unseen_groups)

    # Training stream selection covers every train group with balanced categories.
    stream = manifest["training_stream"]
    assert stream["all_train_groups_covered"] is True
    assert stream["groups_covered"] == stream["train_groups_total"] == len(train_groups)
    assert stream["records"] >= stream["groups_covered"]
    assert set(stream["category_counts"]) == set(
        coverage["by_split_category"]["train"]
    )
    assert all(value > 0 for value in stream["category_counts"].values())
    assert len(stream["hash"]) == 64

    # Provenance flags: synthetic/assistant-authored, never human evidence.
    provenance = manifest["provenance"]
    assert provenance["synthetic"] is True
    assert provenance["ai_authored"] is True
    assert provenance["human_authored"] is False
    assert provenance["human_reviewed"] is False
    assert provenance["acceptance_eligible_human_heldout"] is False
    assert "not acceptance-eligible" in manifest["provenance_note"] or (
        "not\nhuman-authored" in manifest["provenance_note"]
        or "not human-authored" in manifest["provenance_note"]
    )
    assert "acceptance_eligible_human_heldout=false" in manifest["provenance_note"]
    for record in records:
        assert record["provenance"]["human_authored"] is False
        assert record["provenance"]["human_reviewed"] is False
        assert record["provenance"]["synthetic"] is True
        assert record["provenance"]["acceptance_eligible_human_heldout"] is False

    # Compile/roundtrip success for every generated record.
    _assert_record_compiles_and_roundtrips(records)


def test_creative_v2_creative_combinatorial_coverage_and_legacy_isolation(
    full_dataset: tuple[list[dict[str, object]], dict[str, object]],
) -> None:
    records, _manifest = full_dataset
    kind_effect: Counter[str] = Counter()
    motif_counts = 0
    multi_motif = 0
    multi_panel = 0
    all_six_creative = 0
    panel_tile = Counter()
    region_patterns = Counter()
    update_patches = Counter()
    multi_kind_records = 0
    for record in records:
        category = str(record["category"])
        expected = record["expected_design_spec"]
        assert isinstance(expected, dict)
        if category in LEGACY_CATEGORIES:
            assert not (CREATIVE_FIELDS & set(expected))
            assert not (CREATIVE_FIELDS & set(record["model_target"]))
        else:
            assert CREATIVE_FIELDS & set(expected)
        if set(expected) >= CREATIVE_FIELDS:
            assert expected.get("application")
            assert expected.get("physical_dimensions")
            assert expected.get("colourways")
            assert expected.get("motifs")
            assert expected.get("panels")
            assert expected.get("construction")
            all_six_creative += 1
        motifs = expected.get("motifs") or []
        if motifs:
            motif_counts += len(motifs)
            if len(motifs) >= 2:
                multi_motif += 1
                assert len({m["kind"] for m in motifs}) >= 1
                if len({m["kind"] for m in motifs}) >= 2:
                    multi_kind_records += 1
            for motif in motifs:
                kind_effect[f"{motif['kind']}:{motif['effect']}"] += 1
        panels = expected.get("panels") or []
        if panels:
            if len(panels) >= 2:
                multi_panel += 1
            for panel in panels:
                panel_tile["true" if panel.get("tile", True) else "false"] += 1
            dims = expected.get("dimensions") or {"warp": 8, "weft": 8}
            motif_map = {m["id"]: m for m in motifs}
            for panel in panels:
                region = panel["region"]
                x, y, w, h = (
                    region["x"],
                    region["y"],
                    region["width"],
                    region["height"],
                )
                cols, rows = int(dims["warp"]), int(dims["weft"])
                if x >= cols or y >= rows:
                    region_patterns["out_of_bounds"] += 1
                elif x + w > cols or y + h > rows:
                    region_patterns["partial_out_of_bounds"] += 1
                elif (
                    panel.get("motif") in motif_map
                    and panel.get("tile", True) is False
                    and (
                        motif_map[panel["motif"]]["width"] > w
                        or motif_map[panel["motif"]]["height"] > h
                    )
                ):
                    region_patterns["motif_clipped"] += 1
                else:
                    region_patterns["covered"] += 1
        if "update_patch" in record:
            patch = record["update_patch"]
            assert isinstance(patch, dict) and patch
            for key in patch:
                update_patches[str(key)] += 1
        status = expected["status"]
        if category in {"creative_ambiguous", "creative_conflict"}:
            assert status == "clarify"
            assert expected.get("clarifications")
            assert CREATIVE_FIELDS & set(expected)
        if category in {"unsupported", "creative_unsupported"}:
            assert status == "unsupported"
            assert expected.get("unsupported")
            if category == "creative_unsupported":
                assert CREATIVE_FIELDS & set(expected)
    assert motif_counts > 10000
    assert len(kind_effect) == 20
    assert min(kind_effect.values()) >= 100
    assert multi_motif >= 1000
    assert multi_kind_records >= 500
    assert multi_panel >= 1000
    assert all_six_creative >= 500
    assert panel_tile["true"] > 0 and panel_tile["false"] > 0
    assert region_patterns["covered"] > 0
    assert region_patterns["partial_out_of_bounds"] > 0
    assert region_patterns["out_of_bounds"] > 0
    assert region_patterns["motif_clipped"] > 0
    assert len(update_patches) >= 20


def test_validator_v2_detects_tampering_leakage_updates_and_manifest_changes(
    subset_dataset: tuple[list[dict[str, object]], dict[str, object]],
    tmp_path: Path,
) -> None:
    records, _manifest = subset_dataset
    assert validator.validate_v2_records(records)["ok"] is True
    assert validator.validate_records(records)["ok"] is True

    motif_record = next(
        record
        for record in records
        if record["expected_design_spec"].get("motifs")
        and record["expected_design_spec"]["status"] == "ok"
        and record["category"] != "creative_update"
    )
    bad_creative = copy.deepcopy(motif_record)
    bad_creative["expected_design_spec"]["motifs"][0]["id"] = "bad-id"
    bad_creative["expected_design_spec"]["design_spec_id"] = None
    report = validator.validate_v2_records([bad_creative])
    assert report["ok"] is False
    assert any("regex" in error or "motif id" in error for error in report["errors"])

    bad_target = copy.deepcopy(motif_record)
    original_effect = motif_record["expected_design_spec"]["motifs"][0]["effect"]
    bad_target["model_target"]["motifs"][0]["effect"] = (
        "invert" if original_effect == "keep" else "keep"
    )
    report = validator.validate_v2_records([bad_target])
    assert report["ok"] is False
    assert any("model_target" in error for error in report["errors"])

    bad_dsl = {**motif_record, "target_dsl": str(motif_record["target_dsl"]) + "\n"}
    report = validator.validate_v2_records([bad_dsl])
    assert report["ok"] is False
    assert any("target_dsl" in error for error in report["errors"])

    bad_hash = {**motif_record, "prompt_hash": "0" * 64}
    report = validator.validate_v2_records([bad_hash])
    assert report["ok"] is False
    assert any("prompt_hash mismatch" in error for error in report["errors"])

    duplicate_id = {**motif_record}
    report = validator.validate_v2_records([motif_record, duplicate_id])
    assert report["ok"] is False
    assert any("duplicate record_id" in error for error in report["errors"])
    duplicate_prompt = {
        **motif_record,
        "record_id": "tampered_prompt_dup",
    }
    report = validator.validate_v2_records([motif_record, duplicate_prompt])
    assert report["ok"] is False
    assert any(
        "duplicate prompt" in error or "duplicate prompt_hash" in error
        for error in report["errors"]
    )

    legacy_clarify = next(
        record for record in records if record["category"] == "ambiguous"
    )
    bad_legacy = copy.deepcopy(legacy_clarify)
    bad_legacy["expected_design_spec"]["application"] = {
        "product": "scarf",
        "use": None,
        "style": None,
    }
    bad_legacy["model_target"]["application"] = {
        "product": "scarf",
        "use": None,
        "style": None,
    }
    report = validator.validate_v2_records([bad_legacy])
    assert report["ok"] is False
    assert any("non-creative" in error for error in report["errors"])

    update_record = next(
        record for record in records if record["category"] == "creative_update"
    )
    for mutated in (
        {k: v for k, v in update_record.items() if k != "previous_prompt"},
        {k: v for k, v in update_record.items() if k != "update_patch"},
        {**update_record, "update_patch": {}},
        {**update_record, "update_patch": {"bad.key": 1}},
        {**update_record, "prompt": "Refine the previous design please."},
    ):
        report = validator.validate_v2_records([mutated])
        assert report["ok"] is False
    non_update_with_patch = {**motif_record, "update_patch": {"application.style": "minimal"}}
    report = validator.validate_v2_records([non_update_with_patch])
    assert report["ok"] is False
    assert any("only creative_update" in error for error in report["errors"])

    for provenance_mutation in (
        {**motif_record["provenance"], "human_authored": True},
        {**motif_record["provenance"], "human_reviewed": True},
        {**motif_record["provenance"], "synthetic": False},
        {**motif_record["provenance"], "acceptance_eligible_human_heldout": True},
    ):
        bad = {**motif_record, "provenance": provenance_mutation}
        report = validator.validate_v2_records([bad])
        assert report["ok"] is False

    # Group-disjoint split leakage is detected.
    val_record = next(record for record in records if record["split"] == "validation")
    leaked = copy.deepcopy(val_record)
    leaked["split"] = "train"
    leaked["record_id"] = "tampered_split_leak"
    leaked["prompt"] = str(leaked["prompt"]) + " (tampered copy)"
    leaked["prompt_hash"] = sha256_hex({"prompt": leaked["prompt"]})
    report = validator.validate_v2_records([val_record, leaked])
    assert report["ok"] is False
    assert any(
        "multiple splits" in error or "inconsistent split" in error
        for error in report["errors"]
    )
    assert val_record["group_id"] in report["split_groups_leaked"]

    # Independent overlap check detects shared prompts/groups.
    overlap = validator.check_independent_disjoint(records, [copy.deepcopy(records[0])])
    assert overlap["passed"] is False
    assert overlap["overlapping_groups"]
    assert overlap["overlapping_prompt_hashes"]

    # Manifest and file-hash tamper detection on a temporary written dataset.
    output_dir = tmp_path / "v2"
    manifest_path = tmp_path / "v2.manifest.json"
    _, subset_manifest = subset_dataset
    gen.write_dataset(records, copy.deepcopy(subset_manifest), output_dir, manifest_path)
    manifest_report = validator.validate_manifest(
        manifest_path, output_dir=output_dir, require_files=True
    )
    assert manifest_report["ok"] is True, manifest_report["errors"]
    tampered_manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
    tampered_manifest_data["counts"]["total"] += 1
    tampered_manifest_path = tmp_path / "v2-tampered.manifest.json"
    tampered_manifest_path.write_text(
        canonical_json(tampered_manifest_data) + "\n", encoding="utf-8"
    )
    tampered_report = validator.validate_manifest(
        tampered_manifest_path, output_dir=output_dir, require_files=True
    )
    assert tampered_report["ok"] is False
    train_path = output_dir / "train.jsonl"
    train_path.write_text(
        train_path.read_text(encoding="utf-8") + "\n", encoding="utf-8"
    )
    file_tamper_report = validator.validate_manifest(
        manifest_path, output_dir=output_dir, require_files=True
    )
    assert file_tamper_report["ok"] is False


def test_independent_creative_diagnostic_set_contract_and_disjointness(
    independent_dataset: tuple[list[dict[str, object]], dict[str, object]],
    full_dataset: tuple[list[dict[str, object]], dict[str, object]],
    tmp_path: Path,
) -> None:
    records, manifest = independent_dataset
    full_records, full_manifest = full_dataset
    committed = _load_manifest(INDEPENDENT_MANIFEST_PATH)
    for key in ("counts", "coverage", "prompt_hashes", "group_ids_hash", "record_ids_hash"):
        assert committed[key] == manifest[key], f"independent manifest {key} drifted"
    assert committed["file_hash"] != committed["file_sha256"]
    assert len(committed["file_hash"]) == 64
    assert len(committed["file_sha256"]) == 64
    assert committed["output_file"] == "datasets/raw/p6-creative-independent-v1.jsonl"

    assert 400 <= len(records) <= 800
    assert manifest["counts"]["total"] == len(records)
    assert manifest["counts"]["groups"] == 170
    assert all(r["split"] == "heldout_independent_diagnostic" for r in records)
    assert len({r["group_id"] for r in records}) == 170
    assert len({r["prompt"] for r in records}) == len(records)
    assert len({r["record_id"] for r in records}) == len(records)
    assert all(str(r["group_id"]).startswith("igrp_") for r in records)

    # Provenance is explicit synthetic/assistant-authored and never human evidence.
    assert manifest["synthetic"] is True
    assert manifest["ai_authored"] is True
    assert manifest["human_authored"] is False
    assert manifest["human_reviewed"] is False
    assert manifest["acceptance_eligible_human_heldout"] is False
    assert manifest["diagnostic_only"] is True
    provenance = manifest["provenance"]
    assert provenance["synthetic"] is True
    assert provenance["ai_authored"] is True
    assert provenance["human_authored"] is False
    assert provenance["human_reviewed"] is False
    assert provenance["acceptance_eligible_human_heldout"] is False
    assert "not human" in manifest["provenance_note"].lower()
    assert "acceptance_eligible_human_heldout=false" in manifest["provenance_note"]
    for record in records:
        record_provenance = record["provenance"]
        assert record_provenance["synthetic"] is True
        assert record_provenance["ai_authored"] is True
        assert record_provenance["human_authored"] is False
        assert record_provenance["human_reviewed"] is False
        assert record_provenance["acceptance_eligible_human_heldout"] is False
        assert record["dataset_version"] == "p6-creative-independent-v1"
        assert record["source"] == "independent_creative_diagnostic_assistant_authored"

    coverage = manifest["coverage"]
    assert set(coverage["creative_fields"]) == CREATIVE_FIELDS
    assert all(value > 0 for value in coverage["creative_fields"].values())
    assert set(coverage["motif_kinds"]) == {
        "grid",
        "stripes",
        "checker",
        "diamond",
        "border",
    }
    assert set(coverage["motif_effects"]) == {
        "invert",
        "warp_over",
        "weft_over",
        "keep",
    }
    assert len(coverage["motif_kind_effect"]) == 20
    assert all(value > 0 for value in coverage["motif_kind_effect"].values())
    assert coverage["multi_motif_records"] > 0
    assert coverage["multi_panel_records"] > 0
    assert coverage["panel_tile"]["tile_true"] > 0
    assert coverage["panel_tile"]["tile_false"] > 0
    assert set(coverage["panel_region_patterns"]) == {
        "covered",
        "partial_out_of_bounds",
        "out_of_bounds",
        "motif_clipped",
    }
    assert set(coverage["construction_fields"]) == {
        "finish",
        "join",
        "layers",
        "notes",
    }
    assert coverage["update_records"] > 0
    assert coverage["update_patch_fields"]
    by_category = manifest["counts"]["by_category"]
    assert by_category["creative_ambiguous"] > 0
    assert by_category["creative_conflict"] > 0
    assert by_category["creative_unsupported"] > 0
    assert by_category["creative_update"] > 0
    assert by_category["creative_unseen"] > 0
    assert manifest["counts"]["by_status"]["ok"] > 0
    assert manifest["counts"]["by_status"]["clarify"] > 0
    assert manifest["counts"]["by_status"]["unsupported"] > 0
    diversity = coverage["prompt_template_diversity"]
    assert diversity["distinct_prompt_styles"] == 4
    independent_families = set(diversity["template_families"])
    assert independent_families
    assert all(name.startswith("independent-") for name in independent_families)
    v2_families = set(
        full_manifest["coverage"]["prompt_template_diversity"]["template_families"]
    )
    assert not (independent_families & v2_families)

    # Disjoint spec universe values / template families / prompts / groups / ids.
    independent_products = {
        str(r["expected_design_spec"]["application"]["product"])
        for r in records
        if isinstance(r["expected_design_spec"].get("application"), dict)
    }
    assert independent_products
    assert not (independent_products & set(gen.PRODUCTS))
    overlap = validator.check_independent_disjoint(full_records, records)
    assert overlap["passed"] is True, overlap
    assert overlap["overlapping_prompt_hashes"] == []
    assert overlap["overlapping_groups"] == []
    assert overlap["overlapping_record_ids"] == []

    report = validator.validate_v2_records(
        records,
        expected_splits={"heldout_independent_diagnostic"},
        expected_dataset_version="p6-creative-independent-v1",
    )
    assert report["ok"] is True, report["errors"][:10]
    _assert_record_compiles_and_roundtrips(records)

    # Independent manifest verification works and detects tampering.
    ind_output = tmp_path / "p6-creative-independent-v1.jsonl"
    ind_manifest = tmp_path / "ind.manifest.json"
    gen.write_independent_dataset(
        records, copy.deepcopy(manifest), ind_output, ind_manifest
    )
    verified = validator.validate_manifest(
        ind_manifest, output_dir=tmp_path, require_files=True
    )
    assert verified["ok"] is True, verified["errors"]
    tampered = json.loads(ind_manifest.read_text(encoding="utf-8"))
    tampered["human_authored"] = True
    tampered["provenance"]["human_authored"] = True
    tampered_manifest = tmp_path / "ind-tampered.manifest.json"
    tampered_manifest.write_text(
        canonical_json(tampered) + "\n", encoding="utf-8"
    )
    assert (
        validator.validate_manifest(
            tampered_manifest, output_dir=tmp_path, require_files=True
        )["ok"]
        is False
    )
    ind_output.write_text(
        ind_output.read_text(encoding="utf-8") + "\n", encoding="utf-8"
    )
    assert (
        validator.validate_manifest(
            ind_manifest, output_dir=tmp_path, require_files=True
        )["ok"]
        is False
    )
