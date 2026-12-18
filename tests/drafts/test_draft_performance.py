from __future__ import annotations

import statistics
import time

from _helpers import twill_pattern
from weave_drafts import generate_draft


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * fraction)))
    return ordered[index]


def test_256x256_draft_generation_meets_five_second_target() -> None:
    pattern = twill_pattern(256, 256)
    warmup = generate_draft(pattern)
    assert warmup.ok
    assert warmup.draft.rows == 256 and warmup.draft.columns == 256
    assert warmup.draft.shaft_count == 4
    assert warmup.draft.treadle_count == 4
    assert warmup.draft.profile_id == "dobby-4"
    assert warmup.verification.findings == ()
    assert len(warmup.draft.canonical_json()) < 1_000_000

    timings: list[float] = []
    result = warmup
    for _ in range(5):
        started = time.perf_counter()
        result = generate_draft(pattern)
        timings.append(time.perf_counter() - started)

    median = statistics.median(timings)
    p95 = _percentile(timings, 0.95)
    assert result.ok
    assert result.verification.findings == ()
    assert median <= 5.0
    assert p95 <= 5.0
    assert max(timings) <= 5.0
    assert result.draft.artifact_hash() == warmup.draft.artifact_hash()
