"""Simulator configuration and test-only fault injection options (P5 T5.4/T5.6)."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass

from weave_domain.canonical import canonical_json, sha256_hex

from weave_simulator.enums import FaultKind, Operation
from weave_simulator.errors import SimulationConfigError

_OPTION_FIELDS = frozenset({"max_picks", "snapshot_interval", "fault_injection"})
_FAULT_FIELDS = frozenset({"kind", "at_pick", "at_operation"})
_HASH_RE = re.compile(r"^[0-9a-f]{64}$")


def _positive_int(value: object, name: str, *, maximum: int = 4096) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise SimulationConfigError(f"{name} must be an integer")
    if value < 1 or value > maximum:
        raise SimulationConfigError(
            f"{name} must be in 1..{maximum}",
            expected=(f"1..{maximum}",),
            actual=str(value),
        )
    return value


@dataclass(frozen=True, slots=True)
class FaultInjection:
    """Explicit test-only fault trigger; disabled unless configured."""

    kind: FaultKind
    at_pick: int | None = None
    at_operation: Operation | None = None

    def __post_init__(self) -> None:
        if isinstance(self.kind, str) and not isinstance(self.kind, FaultKind):
            try:
                object.__setattr__(self, "kind", FaultKind(self.kind))
            except ValueError as error:
                raise SimulationConfigError(
                    f"unsupported fault injection kind {self.kind!r}",
                    expected=tuple(item.value for item in FaultKind),
                    actual=str(self.kind),
                ) from error
        if not isinstance(self.kind, FaultKind):
            raise SimulationConfigError("fault injection kind must be a FaultKind")
        if self.at_pick is not None and (
            isinstance(self.at_pick, bool)
            or not isinstance(self.at_pick, int)
            or self.at_pick < 0
        ):
            raise SimulationConfigError("fault injection at_pick must be >= 0 or None")
        if isinstance(self.at_operation, str) and not isinstance(
            self.at_operation, Operation
        ):
            try:
                object.__setattr__(
                    self, "at_operation", Operation(self.at_operation)
                )
            except ValueError as error:
                raise SimulationConfigError(
                    f"unsupported fault injection operation {self.at_operation!r}"
                ) from error
        if self.at_operation is not None and not isinstance(
            self.at_operation, Operation
        ):
            raise SimulationConfigError(
                "fault injection at_operation must be an Operation or None"
            )

    def matches(self, pick_index: int, operation: Operation | None) -> bool:
        if self.at_pick is not None and self.at_pick != pick_index:
            return False
        return not (
            self.at_operation is not None and self.at_operation != operation
        )

    def to_document(self) -> dict[str, object]:
        return {
            "kind": self.kind.value,
            "at_pick": self.at_pick,
            "at_operation": (
                self.at_operation.value if self.at_operation is not None else None
            ),
        }

    @classmethod
    def from_document(cls, value: object) -> FaultInjection:
        if not isinstance(value, Mapping):
            raise SimulationConfigError("fault_injection must be an object or null")
        unknown = set(value) - _FAULT_FIELDS
        if unknown:
            raise SimulationConfigError(
                "unknown fault_injection field(s): "
                + ", ".join(sorted(str(key) for key in unknown))
            )
        raw_kind = value.get("kind")
        if not isinstance(raw_kind, str):
            raise SimulationConfigError("fault_injection.kind must be a string")
        raw_pick = value.get("at_pick")
        if raw_pick is not None and (
            isinstance(raw_pick, bool) or not isinstance(raw_pick, int)
        ):
            raise SimulationConfigError("fault_injection.at_pick must be an integer or null")
        raw_operation = value.get("at_operation")
        operation: Operation | None = None
        if raw_operation is not None:
            if not isinstance(raw_operation, str):
                raise SimulationConfigError(
                    "fault_injection.at_operation must be a string or null"
                )
            try:
                operation = Operation(raw_operation)
            except ValueError as error:
                raise SimulationConfigError(
                    f"unsupported fault injection operation {raw_operation!r}"
                ) from error
        try:
            kind = FaultKind(raw_kind)
        except ValueError as error:
            raise SimulationConfigError(
                f"unsupported fault injection kind {raw_kind!r}"
            ) from error
        return cls(kind=kind, at_pick=raw_pick, at_operation=operation)


@dataclass(frozen=True, slots=True)
class SimulatorOptions:
    """Simulation options; defaults match D-13/Q-12 bounds.

    ``max_picks`` bounds a single ``fast_forward`` call (default 100).
    ``snapshot_interval`` creates a snapshot every N completed picks (default
    50). ``fault_injection`` is a test-only hook disabled by default and never
    mutates the canonical draft artifact.
    """

    max_picks: int = 100
    snapshot_interval: int = 50
    fault_injection: FaultInjection | Mapping[str, object] | str | bool | None = None

    def __post_init__(self) -> None:
        parsed_max = _positive_int(self.max_picks, "max_picks")
        parsed_interval = _positive_int(
            self.snapshot_interval, "snapshot_interval"
        )
        object.__setattr__(self, "max_picks", parsed_max)
        object.__setattr__(self, "snapshot_interval", parsed_interval)
        raw = self.fault_injection
        parsed: FaultInjection | None
        if raw is None or raw is False:
            parsed = None
        elif raw is True:
            parsed = FaultInjection(kind=FaultKind.INVALID_PHASE)
        elif isinstance(raw, FaultInjection):
            parsed = raw
        elif isinstance(raw, str):
            try:
                parsed = FaultInjection(kind=FaultKind(raw))
            except ValueError as error:
                raise SimulationConfigError(
                    f"unsupported fault injection kind {raw!r}"
                ) from error
        elif isinstance(raw, Mapping):
            parsed = FaultInjection.from_document(raw)
        else:
            raise SimulationConfigError(
                "fault_injection must be FaultInjection, object, string, boolean or None"
            )
        object.__setattr__(self, "fault_injection", parsed)

    @property
    def fault_injection_config(self) -> FaultInjection | None:
        value = self.fault_injection
        return value if isinstance(value, FaultInjection) else None

    @property
    def max_fast_forward_picks(self) -> int:
        return self.max_picks

    def to_document(self) -> dict[str, object]:
        fault = self.fault_injection_config
        return {
            "max_picks": self.max_picks,
            "snapshot_interval": self.snapshot_interval,
            "fault_injection": fault.to_document() if fault is not None else None,
        }

    def canonical_json(self) -> str:
        return canonical_json(self.to_document())

    def content_hash(self) -> str:
        return sha256_hex(self.to_document())

    @classmethod
    def from_document(cls, value: object) -> SimulatorOptions:
        if not isinstance(value, Mapping):
            raise SimulationConfigError("simulator options must be an object")
        unknown = set(value) - _OPTION_FIELDS
        if unknown:
            raise SimulationConfigError(
                "unknown simulator option field(s): "
                + ", ".join(sorted(str(key) for key in unknown))
            )
        max_picks = value.get("max_picks", 100)
        snapshot_interval = value.get("snapshot_interval", 50)
        if isinstance(max_picks, bool) or not isinstance(max_picks, int):
            raise SimulationConfigError("max_picks must be an integer")
        if isinstance(snapshot_interval, bool) or not isinstance(
            snapshot_interval, int
        ):
            raise SimulationConfigError("snapshot_interval must be an integer")
        raw_fault = value.get("fault_injection")
        fault: FaultInjection | None = None
        if raw_fault is not None:
            fault = FaultInjection.from_document(raw_fault)
        return cls(
            max_picks=max_picks,
            snapshot_interval=snapshot_interval,
            fault_injection=fault,
        )



__all__ = ["FaultInjection", "SimulatorOptions"]
