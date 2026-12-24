"""In-memory, thread-safe metrics counters for the R1 single-worker API."""

from __future__ import annotations

import threading
from collections import Counter
from typing import Any


class Metrics:
    """Simple process-local counters exposed at GET /api/v1/metrics."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counters: Counter[str] = Counter()
        self._stage: Counter[str] = Counter()
        self._status: Counter[str] = Counter()

    def inc(self, name: str, amount: int = 1) -> None:
        with self._lock:
            self._counters[name] += amount

    def stage(self, stage: str, outcome: str = "ok") -> None:
        with self._lock:
            self._stage[f"{stage}:{outcome}"] += 1

    def status_code(self, status_code: int) -> None:
        with self._lock:
            self._status[str(status_code)] += 1

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "counters": dict(sorted(self._counters.items())),
                "stages": dict(sorted(self._stage.items())),
                "status_codes": dict(sorted(self._status.items())),
            }

    def reset(self) -> None:
        with self._lock:
            self._counters.clear()
            self._stage.clear()
            self._status.clear()


__all__ = ["Metrics"]
