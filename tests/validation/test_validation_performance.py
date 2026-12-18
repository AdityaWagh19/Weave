from __future__ import annotations

import statistics
import time

from weave_domain import Boundary, Repeat
from weave_domain.diagnostics import ValidationStatus
from weave_patterns import resolve_generator
from weave_validation import (
    SymmetryMode,
    ValidationConstraints,
    ValidationOptions,
    validate_pattern,
)


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * fraction)))
    return ordered[index]


def test_256x256_validation_meets_two_second_target() -> None:
    artifact = resolve_generator("twill", "2/2").generate(
        {},
        Repeat(warp=4, weft=4),
        Repeat(warp=256, weft=256),
    )
    constraints = ValidationConstraints(
        max_float_warp=4,
        max_float_weft=4,
        symmetry=SymmetryMode.HORIZONTAL,
        require_periodic_repeat=True,
    )
    options = ValidationOptions(boundary=Boundary.BOTH)

    warmup = validate_pattern(artifact, constraints=constraints, options=options)
    assert warmup.status == ValidationStatus.INVALID
    assert artifact.rows == 256 and artifact.columns == 256

    timings: list[float] = []
    report = warmup
    for _ in range(5):
        started = time.perf_counter()
        report = validate_pattern(artifact, constraints=constraints, options=options)
        timings.append(time.perf_counter() - started)

    median = statistics.median(timings)
    p95 = _percentile(timings, 0.95)
    assert report.status == ValidationStatus.INVALID
    assert median <= 2.0
    assert p95 <= 2.0
    # Findings and coordinate payloads stay bounded on the large matrix.
    assert len(report.findings) == 2
    for finding in report.findings:
        assert len(finding.coordinates) <= options.max_coordinates
        assert finding.total_occurrences > options.max_coordinates
    assert len(report.canonical_json()) < 100_000


def test_256x256_valid_default_validation_is_bounded() -> None:
    artifact = resolve_generator("twill", "2/2").generate(
        {},
        Repeat(warp=4, weft=4),
        Repeat(warp=256, weft=256),
    )
    warmup = validate_pattern(artifact)
    assert warmup.status == ValidationStatus.VALID
    started = time.perf_counter()
    report = validate_pattern(artifact)
    elapsed = time.perf_counter() - started
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()
    assert elapsed <= 2.0
