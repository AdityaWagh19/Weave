"""Concrete simulation validation rules VAL-SIM-001..003 (P5 T5.7).

Rules consume the immutable simulation payload stored on
``ValidationContext.simulation`` together with the draft payload and expected
pattern matrix. They are defensive: malformed inputs produce error findings,
never rule exceptions.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, cast

from weave_domain.diagnostics import Severity

from weave_validation.rules._draft_util import int_sequence, lift_plan_value
from weave_validation.types import (
    Coordinate,
    Finding,
    Frozen,
    RuleCategory,
    RuleScope,
    ValidationContext,
    freeze_evidence,
)

_PHASE_VALUES = frozenset(
    {
        "idle",
        "shedding",
        "weft_insertion",
        "beat_up",
        "take_up",
        "completed",
        "faulted",
    }
)
_OPERATIONS = (
    "select_shed",
    "open_shed",
    "insert_weft",
    "beat_up",
    "take_up",
    "advance",
)
_OPERATION_INDEX = {name: index for index, name in enumerate(_OPERATIONS)}
_OPERATION_EVENT_TYPES = frozenset({"phase_transition", "pick_commit", "completion"})
_COMMAND_EVENT_TYPES = frozenset(
    {"start", "pause", "resume", "step", "reset", "fast_forward", "stop", "snapshot"}
)
_ALL_EVENT_TYPES = _OPERATION_EVENT_TYPES | _COMMAND_EVENT_TYPES | {"fault"}

_PRE_PHASE = {
    "select_shed": frozenset({"idle", "shedding"}),
    "open_shed": frozenset({"shedding"}),
    "insert_weft": frozenset({"shedding"}),
    "beat_up": frozenset({"weft_insertion"}),
    "take_up": frozenset({"beat_up"}),
    "advance": frozenset({"take_up"}),
}
_POST_PHASE = {
    "select_shed": "shedding",
    "open_shed": "shedding",
    "insert_weft": "weft_insertion",
    "beat_up": "beat_up",
    "take_up": "take_up",
}
_NEXT_OPERATION = {
    "select_shed": "open_shed",
    "open_shed": "insert_weft",
    "insert_weft": "beat_up",
    "beat_up": "take_up",
    "take_up": "advance",
}


def _empty_parameters() -> Mapping[str, Frozen]:
    return MappingProxyType({})


def _finding(
    *,
    rule_id: str,
    category: RuleCategory,
    message: str,
    expected: tuple[str, ...] = (),
    actual: str | None = None,
    coordinates: tuple[Coordinate, ...] = (),
    evidence: Mapping[str, object] | None = None,
    total_occurrences: int = 1,
    suggested_action: str | None = None,
) -> Finding:
    return Finding(
        rule_id=rule_id,
        category=category,
        severity=Severity.ERROR,
        message=message,
        expected=expected,
        actual=actual,
        coordinates=coordinates,
        evidence=freeze_evidence(evidence or {}),
        total_occurrences=max(1, total_occurrences),
        suggested_action=suggested_action,
    )


def _sample[T](values: Sequence[T], limit: int) -> list[T]:
    return list(values[:limit])


def _parse_events(value: object) -> tuple[Mapping[str, object], ...] | None:
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        return None
    events: list[Mapping[str, object]] = []
    for item in value:
        if not isinstance(item, Mapping):
            return None
        events.append(cast("Mapping[str, object]", item))
    return tuple(events)


def _simulation_document(context: ValidationContext) -> Mapping[str, object] | None:
    if context.simulation is None:
        return None
    return cast("Mapping[str, object]", context.simulation)


def _draft_document(context: ValidationContext) -> Mapping[str, object] | None:
    if context.draft is None:
        return None
    return cast("Mapping[str, object]", context.draft)


def _payload_of(event: Mapping[str, object]) -> Mapping[str, object] | None:
    raw = event.get("payload", {})
    if raw is None:
        return {}
    if not isinstance(raw, Mapping):
        return None
    return cast("Mapping[str, object]", raw)


def _operation_of(event: Mapping[str, object]) -> str | None:
    raw = event.get("operation")
    if raw is None:
        return None
    if not isinstance(raw, str):
        return "__invalid__"
    return raw


def _event_type_of(event: Mapping[str, object]) -> str | None:
    raw = event.get("event_type")
    if not isinstance(raw, str):
        return None
    return raw


def _is_reset_event(event: Mapping[str, object]) -> bool:
    return _event_type_of(event) == "reset"


def _is_fault_event(event: Mapping[str, object]) -> bool:
    return _event_type_of(event) == "fault"


def _is_operation_event(event: Mapping[str, object]) -> bool:
    event_type = _event_type_of(event)
    operation = _operation_of(event)
    if event_type == "fault":
        return False
    if event_type in _COMMAND_EVENT_TYPES:
        return False
    if operation is not None:
        return True
    return event_type in _OPERATION_EVENT_TYPES


@dataclass(frozen=True, slots=True)
class SimulationPhaseTransitionRule:
    """VAL-SIM-001: only legal simulator phase transitions occur."""

    rule_id: str = "VAL-SIM-001"
    category: RuleCategory = RuleCategory.SIMULATION
    scope: RuleScope = RuleScope.SIMULATION
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        simulation = _simulation_document(context)
        if simulation is None:
            return (
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message="Simulation validation requires a simulation payload.",
                    expected=("simulation payload",),
                    actual="missing",
                    evidence={"failure": "missing-simulation"},
                ),
            )
        events = _parse_events(simulation.get("events"))
        if events is None:
            return (
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message="simulation.events must be a sequence of event objects.",
                    expected=("sequence of events",),
                    actual="malformed",
                    evidence={"failure": "malformed-events"},
                ),
            )
        findings: list[Finding] = []
        expected_operation: str = "select_shed"
        current_phase = "idle"
        completed = False
        faulted = False
        for index, event in enumerate(events):
            seq = event.get("sequence_number")
            event_type = _event_type_of(event)
            payload = _payload_of(event)
            if payload is None:
                findings.append(
                    _finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        message="Event payload must be an object.",
                        expected=("event payload object",),
                        actual="malformed",
                        evidence={"event_index": index, "sequence_number": seq},
                    )
                )
                continue
            if event_type is None:
                findings.append(
                    _finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        message="Event is missing a valid event_type.",
                        expected=("known event_type",),
                        actual="missing",
                        evidence={"event_index": index, "sequence_number": seq},
                    )
                )
                continue
            if event_type not in _ALL_EVENT_TYPES:
                findings.append(
                    _finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        message=f"Unknown simulation event_type {event_type!r}.",
                        expected=("known event_type",),
                        actual=event_type,
                        evidence={
                            "event_index": index,
                            "sequence_number": seq,
                            "event_type": event_type,
                        },
                    )
                )
                continue
            if event_type == "reset":
                expected_operation = "select_shed"
                current_phase = "idle"
                completed = False
                faulted = False
                continue
            if event_type == "fault":
                faulted = True
                reason = payload.get("reason")
                findings.append(
                    _finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        message=(
                            "Simulation terminated with a fault event: "
                            + (str(reason) if reason is not None else "unspecified")
                            + "."
                        ),
                        expected=("legal transitions completed without a fault",),
                        actual=str(reason) if reason is not None else "fault",
                        evidence={
                            "event_index": index,
                            "sequence_number": seq,
                            "reason": reason,
                            "payload": dict(payload),
                        },
                    )
                )
                continue
            if event_type in _COMMAND_EVENT_TYPES:
                continue
            if not _is_operation_event(event):
                continue
            operation = _operation_of(event)
            if operation == "__invalid__":
                findings.append(
                    _finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        message="Event operation must be a string operation label or null.",
                        expected=("known operation",),
                        actual="invalid type",
                        evidence={"event_index": index, "sequence_number": seq},
                    )
                )
                continue
            if operation is None:
                findings.append(
                    _finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        message="Operation event is missing an operation label.",
                        expected=("operation label",),
                        actual="missing",
                        evidence={"event_index": index, "sequence_number": seq},
                    )
                )
                continue
            if operation not in _OPERATION_INDEX:
                findings.append(
                    _finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        message=f"Unknown simulator operation {operation!r}.",
                        expected=("one of " + ", ".join(_OPERATIONS),),
                        actual=operation,
                        evidence={
                            "event_index": index,
                            "sequence_number": seq,
                            "operation": operation,
                        },
                    )
                )
                continue
            if faulted:
                findings.append(
                    _finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        message=(
                            "Operation event occurs after a fault without a reset."
                        ),
                        expected=("no operation events after FAULT until RESET",),
                        actual=operation,
                        evidence={
                            "event_index": index,
                            "sequence_number": seq,
                            "operation": operation,
                        },
                    )
                )
                continue
            if completed:
                findings.append(
                    _finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        message=(
                            "Operation event occurs after completion without a reset."
                        ),
                        expected=("no operation events after COMPLETED until RESET",),
                        actual=operation,
                        evidence={
                            "event_index": index,
                            "sequence_number": seq,
                            "operation": operation,
                        },
                    )
                )
                continue

            violations: list[str] = []
            if operation != expected_operation:
                violations.append(
                    f"expected operation {expected_operation}, got {operation}"
                )
            if current_phase not in _PRE_PHASE[operation]:
                violations.append(
                    f"operation {operation} is illegal in phase {current_phase}"
                )
            expected_post = (
                None if operation == "advance" else _POST_PHASE[operation]
            )
            from_phase = payload.get("from_phase")
            to_phase = payload.get("to_phase")
            if from_phase is not None:
                if not isinstance(from_phase, str) or from_phase not in _PHASE_VALUES:
                    violations.append("payload.from_phase is not a valid phase")
                elif from_phase != current_phase:
                    violations.append(
                        f"payload.from_phase {from_phase} does not equal "
                        f"current phase {current_phase}"
                    )
            if to_phase is not None:
                if not isinstance(to_phase, str) or to_phase not in _PHASE_VALUES:
                    violations.append("payload.to_phase is not a valid phase")
                elif operation == "advance":
                    if to_phase not in ("shedding", "completed"):
                        violations.append(
                            "advance must transition to shedding or completed"
                        )
                elif to_phase != expected_post:
                    violations.append(
                        f"payload.to_phase {to_phase} does not equal expected "
                        f"phase {expected_post}"
                    )
            if operation == "advance":
                if isinstance(to_phase, str) and to_phase == "completed":
                    next_phase = "completed"
                    completion = True
                elif to_phase == "shedding" or to_phase is None:
                    next_phase = "shedding"
                    completion = False
                else:
                    next_phase = "shedding"
                    completion = False
            else:
                assert expected_post is not None
                next_phase = expected_post
                completion = False

            if violations:
                findings.append(
                    _finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        message=(
                            "Illegal simulator transition: "
                            + "; ".join(violations)
                            + "."
                        ),
                        expected=(
                            f"operation {expected_operation} from phase "
                            f"{current_phase}",
                        ),
                        actual=f"operation {operation}",
                        evidence={
                            "event_index": index,
                            "sequence_number": seq,
                            "operation": operation,
                            "expected_operation": expected_operation,
                            "phase_before": current_phase,
                            "payload_from_phase": from_phase,
                            "payload_to_phase": to_phase,
                            "violations": violations,
                        },
                    )
                )
                # Resynchronize to avoid cascading findings on the same defect.
            current_phase = next_phase
            if completion:
                completed = True
                expected_operation = "select_shed"
            else:
                if operation == "advance":
                    expected_operation = "select_shed"
                else:
                    expected_operation = _NEXT_OPERATION[operation]
        return tuple(findings)


@dataclass(frozen=True, slots=True)
class SimulationPickSequenceRule:
    """VAL-SIM-002: pick count/sequence is consistent."""

    rule_id: str = "VAL-SIM-002"
    category: RuleCategory = RuleCategory.SIMULATION
    scope: RuleScope = RuleScope.SIMULATION
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        simulation = _simulation_document(context)
        if simulation is None:
            return (
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message="Simulation validation requires a simulation payload.",
                    expected=("simulation payload",),
                    actual="missing",
                    evidence={"failure": "missing-simulation"},
                ),
            )
        events = _parse_events(simulation.get("events"))
        if events is None:
            return (
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message="simulation.events must be a sequence of event objects.",
                    expected=("sequence of events",),
                    actual="malformed",
                    evidence={"failure": "malformed-events"},
                ),
            )
        draft = _draft_document(context)
        if draft is None or "lift_plan" not in draft:
            return (
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message="Simulation validation requires draft.lift_plan.",
                    expected=("draft payload with lift_plan",),
                    actual="missing",
                    evidence={"failure": "missing-draft-lift-plan"},
                ),
            )
        lift_plan = lift_plan_value(draft["lift_plan"])
        if lift_plan is None:
            return (
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message="draft.lift_plan is malformed.",
                    expected=("sequence of lift sets",),
                    actual="malformed",
                    evidence={"failure": "malformed-draft-lift-plan"},
                ),
            )
        expected_picks = len(lift_plan)
        findings: list[Finding] = []

        # Sequence numbers are global, monotonic, duplicate-free and consecutive.
        previous_sequence = 0
        for index, event in enumerate(events):
            seq = event.get("sequence_number")
            if isinstance(seq, bool) or not isinstance(seq, int) or seq < 1:
                findings.append(
                    _finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        message="Event sequence_number must be a positive integer.",
                        expected=("positive integer sequence_number",),
                        actual=str(seq),
                        evidence={"event_index": index, "sequence_number": seq},
                    )
                )
                continue
            if seq != previous_sequence + 1:
                findings.append(
                    _finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        message=(
                            "Event sequence numbers must be consecutive and "
                            f"duplicate-free; expected {previous_sequence + 1}, "
                            f"got {seq}."
                        ),
                        expected=(f"sequence_number {previous_sequence + 1}",),
                        actual=str(seq),
                        evidence={
                            "event_index": index,
                            "expected_sequence_number": previous_sequence + 1,
                            "sequence_number": seq,
                        },
                    )
                )
            previous_sequence = seq

        simulation_id = simulation.get("simulation_id")
        if simulation_id is not None:
            for index, event in enumerate(events):
                event_sim_id = event.get("simulation_id")
                if event_sim_id is not None and event_sim_id != simulation_id:
                    findings.append(
                        _finding(
                            rule_id=self.rule_id,
                            category=self.category,
                            message="Event simulation_id does not match the simulation.",
                            expected=(str(simulation_id),),
                            actual=str(event_sim_id),
                            evidence={
                                "event_index": index,
                                "simulation_id": event_sim_id,
                            },
                        )
                    )

        expected_pick = 0
        expected_operation_index = 0
        completed_picks = 0
        for index, event in enumerate(events):
            seq = event.get("sequence_number")
            event_type = _event_type_of(event)
            if event_type == "reset":
                expected_pick = 0
                expected_operation_index = 0
                completed_picks = 0
                continue
            if event_type == "fault":
                continue
            if event_type in _COMMAND_EVENT_TYPES:
                continue
            if not _is_operation_event(event):
                continue
            operation = _operation_of(event)
            if operation not in _OPERATION_INDEX:
                continue
            pick_index = event.get("pick_index")
            if (
                isinstance(pick_index, bool)
                or not isinstance(pick_index, int)
                or pick_index < 0
            ):
                findings.append(
                    _finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        message="Operation event pick_index must be a non-negative integer.",
                        expected=("non-negative integer pick_index",),
                        actual=str(pick_index),
                        evidence={
                            "event_index": index,
                            "sequence_number": seq,
                            "pick_index": pick_index,
                            "operation": operation,
                        },
                    )
                )
                continue
            expected_operation = _OPERATIONS[expected_operation_index]
            if operation != expected_operation:
                findings.append(
                    _finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        message=(
                            f"Pick operation sequence mismatch: expected "
                            f"{expected_operation}, got {operation}."
                        ),
                        expected=(expected_operation,),
                        actual=operation,
                        coordinates=(Coordinate(pick=pick_index, end=0),),
                        evidence={
                            "event_index": index,
                            "sequence_number": seq,
                            "pick_index": pick_index,
                            "expected_operation": expected_operation,
                            "operation": operation,
                            "expected_pick": expected_pick,
                        },
                    )
                )
                # Resynchronize to the next expected operation after the actual one.
                expected_operation_index = (
                    _OPERATION_INDEX[operation] + 1
                ) % len(_OPERATIONS)
            else:
                expected_operation_index = (expected_operation_index + 1) % len(
                    _OPERATIONS
                )
            if pick_index != expected_pick:
                findings.append(
                    _finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        message=(
                            f"Operation event pick_index {pick_index} does not "
                            f"match expected pick {expected_pick}."
                        ),
                        expected=(str(expected_pick),),
                        actual=str(pick_index),
                        evidence={
                            "event_index": index,
                            "sequence_number": seq,
                            "expected_pick": expected_pick,
                            "pick_index": pick_index,
                            "operation": operation,
                        },
                    )
                )
            if operation == "advance":
                completed_picks += 1
                expected_pick += 1
        if completed_picks != expected_picks:
            findings.append(
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message=(
                        f"Simulation completed {completed_picks} pick(s); the draft "
                        f"lift plan requires {expected_picks} pick(s)."
                    ),
                    expected=(f"{expected_picks} picks",),
                    actual=f"{completed_picks} picks",
                    evidence={
                        "expected_picks": expected_picks,
                        "completed_picks": completed_picks,
                    },
                )
            )
        if expected_operation_index != 0 and completed_picks == expected_picks:
            findings.append(
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message="Simulation ended with an incomplete pick operation cycle.",
                    expected=("complete six-operation pick cycle",),
                    actual=_OPERATIONS[expected_operation_index],
                    evidence={
                        "expected_operation": _OPERATIONS[expected_operation_index],
                        "completed_picks": completed_picks,
                    },
                )
            )
        return tuple(findings)


@dataclass(frozen=True, slots=True)
class SimulationFinalMatrixRule:
    """VAL-SIM-003: final simulated matrix equals the draft-expected matrix."""

    rule_id: str = "VAL-SIM-003"
    category: RuleCategory = RuleCategory.SIMULATION
    scope: RuleScope = RuleScope.SIMULATION
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        simulation = _simulation_document(context)
        if simulation is None:
            return (
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message="Simulation validation requires a simulation payload.",
                    expected=("simulation payload",),
                    actual="missing",
                    evidence={"failure": "missing-simulation"},
                ),
            )
        if "final_matrix" not in simulation:
            return (
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message="simulation.final_matrix is missing.",
                    expected=("simulated final matrix",),
                    actual="missing",
                    evidence={"failure": "missing-final-matrix"},
                ),
            )
        raw_matrix = simulation["final_matrix"]
        rows = self._parse_matrix(raw_matrix)
        if rows is None:
            return (
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message="simulation.final_matrix is malformed.",
                    expected=("binary row strings or 0/1 cell rows",),
                    actual="malformed",
                    evidence={"failure": "malformed-final-matrix"},
                ),
            )
        expected_matrix = context.matrix
        findings: list[Finding] = []
        if len(rows) != expected_matrix.rows:
            findings.append(
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message=(
                        f"Final simulated matrix has {len(rows)} pick row(s); "
                        f"expected {expected_matrix.rows}."
                    ),
                    expected=(f"{expected_matrix.rows} rows",),
                    actual=f"{len(rows)} rows",
                    evidence={
                        "expected_rows": expected_matrix.rows,
                        "actual_rows": len(rows),
                    },
                )
            )
        width_ok = all(len(row) == expected_matrix.columns for row in rows)
        if not width_ok:
            findings.append(
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message=(
                        "Final simulated matrix row widths do not match the expected "
                        f"pattern width {expected_matrix.columns}."
                    ),
                    expected=(f"{expected_matrix.columns} columns per row",),
                    actual=", ".join(str(len(row)) for row in rows),
                    evidence={
                        "expected_columns": expected_matrix.columns,
                        "actual_row_widths": [len(row) for row in rows],
                    },
                )
            )
        if findings:
            return tuple(findings)
        limit = context.options.max_coordinates
        coordinates: list[Coordinate] = []
        mismatch_count = 0
        first_mismatch: tuple[int, int, int, int] | None = None
        for pick in range(expected_matrix.rows):
            for end in range(expected_matrix.columns):
                expected = expected_matrix.cell(pick, end)
                actual = 1 if rows[pick][end] == "1" else 0
                if expected == actual:
                    continue
                mismatch_count += 1
                if first_mismatch is None:
                    first_mismatch = (pick, end, expected, actual)
                if len(coordinates) < limit:
                    coordinates.append(Coordinate(pick=pick, end=end))
        if mismatch_count == 0:
            return ()
        evidence: dict[str, object] = {
            "mismatch_count": mismatch_count,
            "omitted_coordinates": max(0, mismatch_count - len(coordinates)),
            "expected_matrix_hash": expected_matrix_hash(expected_matrix),
        }
        if first_mismatch is not None:
            evidence["first_mismatch"] = {
                "pick": first_mismatch[0],
                "end": first_mismatch[1],
                "expected": first_mismatch[2],
                "actual": first_mismatch[3],
            }
        return (
            _finding(
                rule_id=self.rule_id,
                category=self.category,
                message=(
                    "Final simulated matrix does not equal the draft-expected "
                    f"pattern matrix ({mismatch_count} mismatch(es))."
                ),
                expected=("final_matrix cell == pattern cell",),
                actual=f"{mismatch_count} mismatch(es)",
                coordinates=tuple(coordinates),
                evidence=evidence,
                total_occurrences=mismatch_count,
                suggested_action=(
                    "Do not accept the simulation; inspect fault/transition evidence "
                    "and replay from a verified draft."
                ),
            ),
        )

    @staticmethod
    def _parse_matrix(value: object) -> tuple[str, ...] | None:
        if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
            return None
        rows: list[str] = []
        for item in value:
            if isinstance(item, str):
                if not item or any(char not in "01" for char in item):
                    return None
                rows.append(item)
                continue
            if isinstance(item, (str, bytes)) or not isinstance(item, Sequence):
                return None
            cells = int_sequence(item)
            if cells is None or any(cell not in (0, 1) for cell in cells) or not cells:
                return None
            rows.append("".join("1" if cell else "0" for cell in cells))
        if not rows:
            return None
        width = len(rows[0])
        if any(len(row) != width for row in rows):
            return None
        return tuple(rows)


def expected_matrix_hash(matrix: Any) -> str | None:
    from weave_domain.canonical import sha256_hex

    return sha256_hex({"rows": list(matrix.to_rows())})


__all__ = [
    "SimulationFinalMatrixRule",
    "SimulationPhaseTransitionRule",
    "SimulationPickSequenceRule",
]
