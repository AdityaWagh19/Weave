from __future__ import annotations

from pathlib import Path

import pytest
from weave_compiler import compile_file, compile_source
from weave_domain.diagnostics import Diagnostic, ErrorCode, Severity, Stage
from weave_patterns import (
    DEFAULT_REGISTRY,
    BasketGenerator,
    GeneratorRegistry,
    PatternError,
    PatternLimits,
    PlainGenerator,
    SatinGenerator,
    TwillGenerator,
    default_registry,
    generate_pattern,
    resolve_generator,
)
from weave_patterns.errors import diagnostic

GOLDEN = Path(__file__).resolve().parents[1] / "golden"


def test_default_registry_has_only_frozen_r1_families() -> None:
    assert DEFAULT_REGISTRY.families() == (
        "basket",
        "diamond",
        "herringbone",
        "plain",
        "satin",
        "twill",
    )
    assert DEFAULT_REGISTRY.variants("plain") == ("plain",)
    assert DEFAULT_REGISTRY.variants("basket") == ("2/2",)
    assert DEFAULT_REGISTRY.variants("twill") == ("2/1", "2/2", "3/1")
    assert DEFAULT_REGISTRY.variants("satin") == ("5-end", "8-end")
    assert DEFAULT_REGISTRY.variants("diamond") == ("2/1", "2/2", "3/1")
    assert DEFAULT_REGISTRY.variants("herringbone") == ("2/1", "2/2", "3/1")
    assert DEFAULT_REGISTRY.variants("rib") == ()
    fresh = default_registry()
    assert fresh is not DEFAULT_REGISTRY
    assert fresh.families() == DEFAULT_REGISTRY.families()


def test_registry_resolves_explicit_variants_and_family_defaults() -> None:
    plain = resolve_generator("plain")
    assert isinstance(plain, PlainGenerator)
    assert plain.variant == "plain"

    basket = resolve_generator("basket")
    assert isinstance(basket, BasketGenerator)
    assert basket.variant == "2/2"

    twill = resolve_generator("twill", "2/2")
    assert isinstance(twill, TwillGenerator)
    assert twill.variant == "2/2"
    assert resolve_generator("twill", "2/1").variant == "2/1"
    assert resolve_generator("twill", "3/1").variant == "3/1"

    satin = resolve_generator("satin", "5-end")
    assert isinstance(satin, SatinGenerator)
    assert satin.variant == "5-end"
    assert resolve_generator("satin", "8-end").variant == "8-end"

    assert resolve_generator("diamond", "2/2").variant == "2/2"
    assert resolve_generator("herringbone", "3/1").variant == "3/1"


@pytest.mark.parametrize(
    ("family", "params", "expected_variant"),
    [
        ("twill", {"warp_over": 2, "weft_over": 2}, "2/2"),
        ("twill", {"warp_over": 2, "weft_over": 1}, "2/1"),
        ("twill", {"warp_over": 3, "weft_over": 1}, "3/1"),
        ("diamond", {"warp_over": 2, "weft_over": 2}, "2/2"),
        ("diamond", {"warp_over": 2, "weft_over": 1}, "2/1"),
        ("herringbone", {"warp_over": 3, "weft_over": 1}, "3/1"),
        ("satin", {"move": 2}, "5-end"),
        ("satin", {"move": 3}, "8-end"),
    ],
)
def test_registry_infers_variant_from_supported_parameters(
    family: str, params: dict[str, object], expected_variant: str
) -> None:
    generator = resolve_generator(family, None, params)
    assert generator.family == family
    assert generator.variant == expected_variant


@pytest.mark.parametrize(
    ("family", "variant", "params", "code"),
    [
        ("rib", None, {}, ErrorCode.PATTERN_UNKNOWN_FAMILY),
        ("jacquard", "plain", {}, ErrorCode.PATTERN_UNKNOWN_FAMILY),
        ("plain", "twill", {}, ErrorCode.PATTERN_UNKNOWN_VARIANT),
        ("basket", "1/1", {}, ErrorCode.PATTERN_UNKNOWN_VARIANT),
        ("twill", "4/4", {}, ErrorCode.PATTERN_UNKNOWN_VARIANT),
        ("twill", None, {}, ErrorCode.PATTERN_UNKNOWN_VARIANT),
        ("twill", None, {"warp_over": 5, "weft_over": 1}, ErrorCode.PATTERN_UNKNOWN_VARIANT),
        ("twill", None, {"warp_over": 2}, ErrorCode.PATTERN_UNKNOWN_VARIANT),
        ("satin", None, {}, ErrorCode.PATTERN_UNKNOWN_VARIANT),
        ("satin", None, {"move": 4}, ErrorCode.PATTERN_UNKNOWN_VARIANT),
        ("diamond", None, {"base": "twill"}, ErrorCode.PATTERN_UNKNOWN_VARIANT),
        ("herringbone", None, {"base": "twill"}, ErrorCode.PATTERN_UNKNOWN_VARIANT),
    ],
)
def test_unknown_family_or_variant_is_a_structured_error(
    family: str,
    variant: str | None,
    params: dict[str, object],
    code: ErrorCode,
) -> None:
    with pytest.raises(PatternError) as excinfo:
        resolve_generator(family, variant, params)
    assert excinfo.value.code == code
    assert excinfo.value.expected
    assert excinfo.value.actual is not None


def test_registry_rejects_duplicate_registration_and_supports_custom_registry() -> None:
    registry = GeneratorRegistry()
    assert registry.families() == ()
    with pytest.raises(PatternError) as excinfo:
        registry.resolve("plain")
    assert excinfo.value.code == ErrorCode.PATTERN_UNKNOWN_FAMILY
    registry.register(PlainGenerator())
    assert registry.families() == ("plain",)
    with pytest.raises(ValueError, match="already registered"):
        registry.register(PlainGenerator())
    generator = registry.resolve("plain")
    assert isinstance(generator, PlainGenerator)


def test_generate_pattern_is_deterministic_for_golden_ir() -> None:
    result = compile_file(GOLDEN / "dsl" / "twill-22.weave")
    assert result.ok and result.ir is not None
    first = generate_pattern(result.ir)
    second = generate_pattern(result.ir)
    assert first.pattern_id == second.pattern_id
    assert first.artifact_hash() == second.artifact_hash()
    assert first.canonical_json() == second.canonical_json()
    assert first.ir_hash == result.ir.content_hash()
    assert first.declared_repeat.warp == 4
    assert first.declared_repeat.weft == 4
    assert first.dimensions.warp == 8
    assert first.dimensions.weft == 8
    assert [step.operation for step in first.transformations] == ["rotate"]


def test_generate_pattern_unknown_variant_is_a_pattern_error() -> None:
    source = '''weave "diamond-no-variant" version "1.0" {
  yarn warp { material: wool }
  yarn weft { material: wool }
  structure diamond {
    base: twill
    repeat: 8x8
  }
}'''
    compiled = compile_source(source)
    assert compiled.ok and compiled.ir is not None
    assert compiled.ir.structure.variant is None
    with pytest.raises(PatternError) as excinfo:
        generate_pattern(compiled.ir)
    assert excinfo.value.code == ErrorCode.PATTERN_UNKNOWN_VARIANT


def test_generate_pattern_enforces_limits() -> None:
    result = compile_file(GOLDEN / "dsl" / "twill-22.weave")
    assert result.ok and result.ir is not None
    limits = PatternLimits(
        max_repeat_warp=4,
        max_repeat_weft=4,
        max_dimension_warp=4,
        max_dimension_weft=8,
    )
    with pytest.raises(PatternError) as excinfo:
        generate_pattern(result.ir, limits=limits)
    assert excinfo.value.code == ErrorCode.PATTERN_LIMIT_EXCEEDED


def test_pattern_error_and_diagnostic_helpers() -> None:
    error = PatternError(
        ErrorCode.PATTERN_INVALID_PARAMETER,
        "bad parameter",
        expected=("1",),
        actual="2",
    )
    assert isinstance(error, ValueError)
    assert str(error) == "bad parameter"
    semantic = error.to_diagnostic()
    assert isinstance(semantic, Diagnostic)
    assert semantic.code == ErrorCode.PATTERN_INVALID_PARAMETER
    assert semantic.severity == Severity.ERROR
    assert semantic.stage == Stage.SEMANTIC
    assert semantic.expected == ("1",)
    assert semantic.actual == "2"
    runtime = error.to_diagnostic(stage=Stage.RUNTIME)
    assert runtime.stage == Stage.RUNTIME

    direct = diagnostic(
        ErrorCode.PATTERN_INVALID_REPEAT,
        "repeat mismatch",
        stage=Stage.RUNTIME,
        expected=("4x4",),
        actual="3x3",
    )
    assert direct.code == ErrorCode.PATTERN_INVALID_REPEAT
    assert direct.stage == Stage.RUNTIME
    assert direct.expected == ("4x4",)
    assert direct.actual == "3x3"
