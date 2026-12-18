from __future__ import annotations

from pathlib import Path

import pytest
from weave_compiler import compile_source
from weave_domain import Repeat
from weave_domain.diagnostics import ValidationStatus
from weave_patterns import apply_transform, generate_pattern, resolve_generator
from weave_validation import (
    SymmetryMode,
    ValidationConstraints,
    ValidationOptions,
    ValidationReport,
    validate_pattern,
    validate_pattern_from_ir,
)

VALID_DSL = sorted(
    path
    for path in (Path(__file__).resolve().parents[1] / "golden" / "dsl").glob("*.weave")
    if not path.name.startswith("invalid-")
)


@pytest.mark.parametrize(
    "path", VALID_DSL, ids=[path.stem for path in VALID_DSL]
)
def test_golden_dsl_artifacts_validate_from_ir(path: Path) -> None:
    source = path.read_text(encoding="utf-8")
    compiled = compile_source(source)
    assert compiled.ok and compiled.ir is not None
    artifact = generate_pattern(compiled.ir)
    report = validate_pattern_from_ir(artifact, compiled.ir)
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()
    assert report.artifact_hash == artifact.artifact_hash()
    assert report.verify() is True
    restored = ValidationReport.from_document(report.to_document())
    assert restored == report


def test_rotated_herringbone_artifact_validates() -> None:
    artifact = resolve_generator("herringbone", "2/2", {"base": "twill", "block": 4}).generate(
        {"base": "twill", "block": 4},
        Repeat(warp=8, weft=4),
    )
    for angle in (0, 90, 180, 270):
        transformed = artifact if angle == 0 else apply_transform(artifact, "rotate", angle)
        report = validate_pattern(transformed)
        assert report.status == ValidationStatus.VALID, (angle, report.findings)
        assert report.artifact_hash == transformed.artifact_hash()


def test_twill_float_violation_end_to_end_on_artifact() -> None:
    artifact = resolve_generator("twill", "2/2").generate({}, Repeat(warp=4, weft=4))
    report = validate_pattern(
        artifact,
        constraints=ValidationConstraints(
            max_float_warp=1,
            max_float_weft=1,
        ),
        options=ValidationOptions(boundary="linear"),  # type: ignore[arg-type]
    )
    assert report.status == ValidationStatus.INVALID
    rule_ids = {finding.rule_id for finding in report.findings}
    assert {"VAL-CON-001", "VAL-FLT-001", "VAL-FLT-002"} <= rule_ids
    assert report.artifact_hash == artifact.artifact_hash()


def test_diamond_symmetry_constraints_validate_on_artifact() -> None:
    artifact = resolve_generator("diamond", "2/2", {"base": "twill"}).generate(
        {"base": "twill"},
        Repeat(warp=8, weft=8),
    )
    report = validate_pattern(
        artifact,
        constraints=ValidationConstraints(symmetry=SymmetryMode.BOTH),
    )
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()


def test_validate_pattern_rejects_non_artifact() -> None:
    from weave_validation import ValidationConfigError

    with pytest.raises(ValidationConfigError):
        validate_pattern("not an artifact")  # type: ignore[arg-type]
