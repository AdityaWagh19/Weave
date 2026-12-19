from __future__ import annotations

import copy

import pytest
from weave_language import (
    DESIGN_SPEC_SCHEMA,
    DESIGN_SPEC_SCHEMA_VERSION,
    DesignSpec,
    DesignSpecError,
    DesignSpecStatus,
    FieldProvenance,
    ProvenanceSource,
    design_spec_json_schema,
    normalize_design_spec,
)


def test_design_spec_schema_shape_and_roundtrip() -> None:
    assert DESIGN_SPEC_SCHEMA_VERSION == "1.0"
    schema = design_spec_json_schema()
    assert schema["$id"] == "https://weave.local/schema/design-spec-1.0.json"
    assert schema["type"] == "object"
    assert schema["additionalProperties"] is False
    assert "status" in schema["required"]
    assert "provenance" in schema["required"]
    properties = schema["properties"]
    assert "structure" in properties and "clarifications" in properties
    assert "unsupported" in properties and "design_spec_id" in properties
    schema["title"] = "mutated"
    assert design_spec_json_schema()["title"] != "mutated"
    assert DESIGN_SPEC_SCHEMA["title"] == "WEAVE DesignSpec 1.0"

    spec = normalize_design_spec(
        {
            "status": "ok",
            "design_id": "twill-design",
            "structure": "twill",
            "variant": "2/2",
            "repeat": {"warp": 4, "weft": 4},
            "dimensions": {"warp": 8, "weft": 8},
            "notes": "canonical twill",
        }
    )
    assert spec.status == DesignSpecStatus.OK
    assert spec.structure == "twill"
    assert spec.variant == "2/2"
    assert spec.repeat is not None and (spec.repeat.warp, spec.repeat.weft) == (4, 4)
    assert spec.dimensions is not None
    assert spec.parameters["warp_over"] == 2
    assert spec.parameters["weft_over"] == 2
    assert spec.parameters["step"] == 1
    assert spec.parameters["direction"] == "right"
    assert spec.provenance["structure"].source == ProvenanceSource.EXPLICIT
    assert spec.provenance["parameters.warp_over"].source == ProvenanceSource.INFERRED
    assert spec.provenance["parameters.step"].source == ProvenanceSource.DEFAULTED
    assert spec.design_spec_id.startswith("ds_")
    assert len(spec.design_spec_id) == 27
    assert spec.verify() is True
    document = spec.to_document()
    restored = DesignSpec.from_document(copy.deepcopy(document))
    assert restored == spec
    assert restored.canonical_json() == spec.canonical_json()
    assert restored.design_spec_id == spec.design_spec_id

    with pytest.raises(DesignSpecError):
        DesignSpec.from_document({**document, "unknown": 1})
    tampered = copy.deepcopy(document)
    tampered["design_spec_id"] = "ds_" + "0" * 24
    with pytest.raises(DesignSpecError):
        DesignSpec.from_document(tampered)
    tampered = copy.deepcopy(document)
    tampered["status"] = "bogus"
    with pytest.raises(DesignSpecError):
        DesignSpec.from_document(tampered)
    with pytest.raises(DesignSpecError):
        DesignSpec.from_document({**document, "schema_version": "2.0"})


def test_normalization_defaults_derivations_and_provenance() -> None:
    plain = normalize_design_spec({"status": "ok", "structure": "plain"})
    assert plain.status == DesignSpecStatus.OK
    assert plain.repeat is not None and (plain.repeat.warp, plain.repeat.weft) == (2, 2)
    assert plain.variant == "plain"
    assert plain.provenance["structure"].source == ProvenanceSource.EXPLICIT
    assert plain.provenance["repeat"].source == ProvenanceSource.DEFAULTED
    assert plain.provenance["variant"].source == ProvenanceSource.DEFAULTED

    basket = normalize_design_spec({"status": "ok", "structure": "basket"})
    assert basket.status == DesignSpecStatus.OK
    assert basket.variant == "2/2"
    assert basket.repeat is not None and basket.repeat.warp == 4

    twill = normalize_design_spec(
        {"status": "ok", "structure": "twill", "variant": "2/1"}
    )
    assert twill.status == DesignSpecStatus.OK
    assert twill.repeat is not None and twill.repeat.warp == 3
    assert twill.parameters["warp_over"] == 2
    assert twill.parameters["weft_over"] == 1
    assert twill.provenance["repeat"].source == ProvenanceSource.DEFAULTED
    assert twill.provenance["parameters.warp_over"].source == ProvenanceSource.INFERRED

    twill_by_counts = normalize_design_spec(
        {
            "status": "ok",
            "structure": "twill",
            "parameters": {"warp_over": 3, "weft_over": 1},
        }
    )
    assert twill_by_counts.variant == "3/1"
    assert twill_by_counts.provenance["variant"].source == ProvenanceSource.INFERRED

    satin = normalize_design_spec(
        {"status": "ok", "structure": "satin", "variant": "5-end"}
    )
    assert satin.status == DesignSpecStatus.OK
    assert satin.parameters["move"] == 2
    assert satin.parameters["face"] == "warp"
    assert satin.repeat is not None and satin.repeat.warp == 5
    assert satin.provenance["parameters.move"].source == ProvenanceSource.INFERRED
    assert satin.provenance["parameters.face"].source == ProvenanceSource.DEFAULTED

    diamond = normalize_design_spec(
        {"status": "ok", "structure": "diamond", "variant": "2/2"}
    )
    assert diamond.status == DesignSpecStatus.OK
    assert diamond.parameters["base"] == "twill"
    assert diamond.repeat is not None and diamond.repeat.warp == 8
    assert diamond.provenance["parameters.base"].source == ProvenanceSource.DEFAULTED

    herringbone = normalize_design_spec(
        {"status": "ok", "structure": "herringbone", "variant": "2/1"}
    )
    assert herringbone.status == DesignSpecStatus.OK
    assert herringbone.parameters["block"] == 4
    assert herringbone.repeat is not None and (
        herringbone.repeat.warp,
        herringbone.repeat.weft,
    ) == (8, 3)


def test_clarification_and_unsupported_behavior() -> None:
    missing = normalize_design_spec({})
    assert missing.status == DesignSpecStatus.CLARIFY
    assert missing.clarifications
    assert missing.clarifications[0].field == "structure"

    missing_variant = normalize_design_spec(
        {"status": "ok", "structure": "twill"}
    )
    assert missing_variant.status == DesignSpecStatus.CLARIFY
    assert any(item.field == "variant" for item in missing_variant.clarifications)

    conflict = normalize_design_spec(
        {
            "status": "ok",
            "structure": "twill",
            "variant": "2/2",
            "parameters": {"warp_over": 3, "weft_over": 1},
        }
    )
    assert conflict.status == DesignSpecStatus.CLARIFY
    assert any("conflicts" in item.reason for item in conflict.clarifications)

    bad_repeat = normalize_design_spec(
        {"status": "ok", "structure": "twill", "variant": "2/2", "repeat": {"warp": 3, "weft": 3}}
    )
    assert bad_repeat.status == DesignSpecStatus.CLARIFY
    assert any(item.field == "repeat" for item in bad_repeat.clarifications)

    bad_step = normalize_design_spec(
        {
            "status": "ok",
            "structure": "twill",
            "variant": "2/2",
            "parameters": {"step": 2},
        }
    )
    assert bad_step.status == DesignSpecStatus.UNSUPPORTED
    assert any("step=2" in item.item for item in bad_step.unsupported)

    unsupported_structure = normalize_design_spec(
        {"status": "ok", "structure": "waffle"}
    )
    assert unsupported_structure.status == DesignSpecStatus.UNSUPPORTED
    assert unsupported_structure.unsupported

    unsupported_variant = normalize_design_spec(
        {"status": "ok", "structure": "twill", "variant": "4/4"}
    )
    assert unsupported_variant.status == DesignSpecStatus.UNSUPPORTED
    assert unsupported_variant.variant is None


def test_yarn_constraints_loom_and_transformation_validation() -> None:
    with pytest.raises(DesignSpecError):
        normalize_design_spec(
            {
                "status": "ok",
                "structure": "plain",
                "repeat": {"warp": 2, "weft": 2},
                "yarn_systems": {
                    "warp": {
                        "system": "warp",
                        "material": "cotton",
                        "colours": ["blue", "#AABBCC"],
                        "colour_repeat": ["blue", "white"],
                        "density": {"amount": 24, "unit": "ends_per_cm"},
                    }
                },
            }
        )

    valid = normalize_design_spec(
        {
            "status": "ok",
            "structure": "plain",
            "repeat": {"warp": 2, "weft": 2},
            "yarn_systems": {
                "warp": {
                    "system": "warp",
                    "material": "cotton",
                    "colours": ["blue", "#aabbcc"],
                    "colour_repeat": ["blue", "#aabbcc"],
                    "density": {"amount": 24, "unit": "ends_per_cm"},
                },
                "weft": {
                    "system": "weft",
                    "colours": ["white"],
                    "density": {"amount": 20, "unit": "picks_per_cm"},
                },
            },
            "constraints": {"max_float_warp": 1, "max_float_weft": 1, "symmetry": "none"},
            "loom_target": {"profile": "auto", "shafts": 4},
            "transformations": [{"operation": "rotate", "value": 90}],
        }
    )
    assert valid.status == DesignSpecStatus.OK
    assert valid.yarn_warp is not None
    assert valid.yarn_warp.colours == ("blue", "#aabbcc")
    assert valid.constraints.max_float_warp == 1
    assert valid.loom_target is not None and valid.loom_target.shafts == 4
    assert valid.transformations[0].operation == "rotate"
    assert valid.provenance["yarn_systems"].source == ProvenanceSource.EXPLICIT

    with pytest.raises(DesignSpecError):
        normalize_design_spec(
            {
                "status": "ok",
                "structure": "plain",
                "repeat": {"warp": 2, "weft": 2},
                "yarn_systems": {
                    "warp": {
                        "system": "warp",
                        "density": {"amount": 24, "unit": "picks_per_cm"},
                    }
                },
            }
        )
    with pytest.raises(DesignSpecError):
        normalize_design_spec(
            {"status": "ok", "structure": "plain", "unknown_field": 1}
        )
    with pytest.raises(DesignSpecError):
        normalize_design_spec(
            {"status": "ok", "structure": "plain", "repeat": {"warp": 0, "weft": 2}}
        )


def test_provenance_contract_is_required_for_ok_specs() -> None:
    with pytest.raises(DesignSpecError):
        DesignSpec(
            status=DesignSpecStatus.OK,
            structure="plain",
            repeat=None,
        )
    spec = normalize_design_spec({"status": "ok", "structure": "plain"})
    provenance = dict(spec.provenance)
    del provenance["structure"]
    with pytest.raises(DesignSpecError):
        DesignSpec(
            status=DesignSpecStatus.OK,
            structure=spec.structure,
            variant=spec.variant,
            repeat=spec.repeat,
            parameters=dict(spec.parameters),
            provenance=provenance,
        )
    assert FieldProvenance("explicit", "x").source == ProvenanceSource.EXPLICIT
    with pytest.raises(DesignSpecError):
        FieldProvenance("unknown")  # type: ignore[arg-type]
