"""Conversions between deterministic core artifact documents and API schemas."""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from typing import Any, cast

from weave_compiler import (
    ConstraintIR,
    InterlacementSpec,
    LoomTarget,
    Provenance,
    RepeatIR,
    SourceInfo,
    StructureIR,
    TransformationIR,
    WeaveIR,
    YarnSystemIR,
)
from weave_design import DesignError
from weave_drafts import (
    DraftArtifact,
    DraftCapabilityError,
    DraftError,
    DraftProfileError,
    DraftVerificationError,
)
from weave_language import (
    DesignSpec,
    DesignSpecError,
    EmitterError,
    LanguageError,
    normalize_design_spec,
)
from weave_patterns import PatternArtifact, PatternArtifactError, PatternError
from weave_simulator import SimulationError, SimulationResult
from weave_validation import (
    ValidationError,
    ValidationReport,
    ValidationReportError,
)

from weave_api.artifacts import MEDIA_JSON
from weave_api.errors import ApiError

_PATTERN_DOCUMENT_FIELDS = frozenset(
    {
        "artifact_type",
        "schema_version",
        "ir_hash",
        "rows",
        "columns",
        "dimensions",
        "encoding",
        "repeat",
        "declared_repeat",
        "fundamental_repeat",
        "matrix",
        "generator",
        "parameters",
        "transformations",
        "yarn_systems",
        "warnings",
        "pattern_id",
        "artifact_hash",
    }
)
_DRAFT_DOCUMENT_FIELDS = frozenset(
    {
        "artifact_type",
        "schema_version",
        "pattern_id",
        "pattern_hash",
        "loom_profile",
        "loom_profile_ref",
        "profile_selection",
        "realization",
        "rows",
        "columns",
        "shaft_count",
        "treadle_count",
        "threading",
        "lift_plan",
        "tie_up",
        "treadling",
        "reed",
        "compiler_version",
        "algorithm",
        "algorithm_version",
        "warnings",
        "provenance",
        "draft_id",
        "draft_hash",
    }
)


def normalize_finding(finding: Mapping[str, Any]) -> dict[str, Any]:
    """Normalize core Finding/DSS diagnostics into the API finding shape."""
    raw = dict(finding)
    evidence = raw.get("evidence")
    evidence_map = evidence if isinstance(evidence, Mapping) else {}
    raw_coords = raw.get("coordinates")
    coordinates: list[dict[str, Any]] = []
    if isinstance(raw_coords, Sequence) and not isinstance(raw_coords, (str, bytes)):
        for coord in raw_coords:
            if isinstance(coord, Mapping):
                if "pick" in coord and "end" in coord:
                    coordinates.append(
                        {
                            "x": coord.get("end"),
                            "y": coord.get("pick"),
                            "pick": coord.get("pick"),
                            "end": coord.get("end"),
                        }
                    )
                else:
                    coordinates.append(dict(coord))
            else:
                coordinates.append({"value": coord})
    rule_id = raw.get("rule_id") or raw.get("code") or "RULE"
    severity = raw.get("severity") or raw.get("level") or "error"
    message = raw.get("message") or raw.get("reason") or "Validation finding"
    direction = raw.get("direction")
    if direction is None:
        maybe_direction = evidence_map.get("direction")
        if isinstance(maybe_direction, str):
            direction = maybe_direction
    suggestion = raw.get("suggestion")
    if suggestion is None:
        suggestion = raw.get("suggested_action")
    normalized: dict[str, Any] = {
        "rule_id": str(rule_id),
        "severity": str(severity),
        "message": str(message),
        "coordinates": coordinates if raw_coords is not None else None,
        "direction": direction,
        "expected": raw.get("expected", []),
        "actual": raw.get("actual"),
        "span": raw.get("span"),
        "suggestion": suggestion,
    }
    for key, value in raw.items():
        if key not in normalized and key not in {"suggested_action"}:
            normalized[key] = value
    return normalized


def normalize_findings(findings: Sequence[Mapping[str, Any]] | None) -> list[dict[str, Any]]:
    if not findings:
        return []
    return [normalize_finding(item) for item in findings if isinstance(item, Mapping)]


def diagnostics_to_findings(
    diagnostics: Sequence[Mapping[str, Any]] | None,
) -> list[dict[str, Any]]:
    return normalize_findings(diagnostics)


def validation_report_to_api(
    report: ValidationReport | Mapping[str, Any],
) -> dict[str, Any]:
    if isinstance(report, ValidationReport):
        document = report.to_document()
    else:
        document = copy.deepcopy(dict(report))
    status = document.get("status")
    document["ok"] = status == "valid"
    document["findings"] = normalize_findings(document.get("findings"))
    summary = document.get("summary")
    if not isinstance(summary, Mapping):
        findings = document.get("findings") or []
        counts = {"errors": 0, "warnings": 0, "info": 0, "inconclusive": 0}
        for item in findings:
            sev = str(item.get("severity", ""))
            if sev == "error":
                counts["errors"] += 1
            elif sev == "warning":
                counts["warnings"] += 1
            elif sev == "info":
                counts["info"] += 1
            if item.get("inconclusive"):
                counts["inconclusive"] += 1
        counts["total"] = len(findings)
        document["summary"] = counts
    return document


def pattern_rows_to_ints(rows: Sequence[str]) -> list[list[int]]:
    return [[1 if ch == "1" else 0 for ch in row] for row in rows]


def matrix_ints_to_rows(matrix: Sequence[Sequence[Any]]) -> list[str]:
    rows: list[str] = []
    for row in matrix:
        if isinstance(row, (str, bytes)):
            text = row.decode("utf-8") if isinstance(row, bytes) else row
            if not text or any(ch not in "01" for ch in text):
                raise ValueError("matrix rows must contain only 0/1")
            rows.append(text)
            continue
        if not isinstance(row, Sequence):
            raise ValueError("matrix row must be a sequence")
        chars: list[str] = []
        for cell in row:
            if isinstance(cell, bool):
                raise ValueError("matrix cells must be integers 0/1")
            if cell in (0, 1):
                chars.append(str(int(cell)))
            elif isinstance(cell, str) and cell in ("0", "1"):
                chars.append(cell)
            else:
                raise ValueError("matrix cells must be 0/1")
        rows.append("".join(chars))
    if rows:
        width = len(rows[0])
        if any(len(row) != width for row in rows):
            raise ValueError("matrix rows must have equal width")
    return rows


def pattern_artifact_to_stored_doc(pattern: PatternArtifact) -> dict[str, Any]:
    return cast("dict[str, Any]", pattern.to_document())


def pattern_artifact_to_api_doc(pattern: PatternArtifact) -> dict[str, Any]:
    document = copy.deepcopy(cast("dict[str, Any]", pattern.to_document()))
    document["matrix"] = pattern_rows_to_ints(pattern.matrix.to_rows())
    declared = document.get("repeat")
    if isinstance(declared, Mapping):
        document["declared_repeat"] = dict(declared)
    document["repeat"] = dict(declared) if isinstance(declared, Mapping) else declared
    document["ok"] = True
    return document


def draft_artifact_to_api_doc(
    draft: DraftArtifact, *, verification_status: str | None = None
) -> dict[str, Any]:
    document = copy.deepcopy(cast("dict[str, Any]", draft.to_document()))
    if verification_status is not None:
        document["verification_status"] = verification_status
    denominator = draft.tie_up
    if denominator is None:
        document.setdefault("tie_up", None)
    return document


def simulation_result_to_api_doc(
    result: SimulationResult,
    *,
    include_events: bool = True,
) -> dict[str, Any]:
    document = copy.deepcopy(cast("dict[str, Any]", result.to_document()))
    raw_final = document.get("final_matrix")
    if isinstance(raw_final, list):
        document["final_matrix"] = pattern_rows_to_ints(raw_final)
    raw_expected = document.get("expected_matrix")
    if isinstance(raw_expected, list):
        document["expected_matrix"] = pattern_rows_to_ints(raw_expected)
    document["ok"] = bool(result.ok)
    if "events" in document:
        document["events"] = [
            normalize_simulation_event(event) for event in document["events"]
        ]
        if not include_events:
            document.pop("events", None)
    verification = document.get("verification")
    if isinstance(verification, Mapping):
        document["verification"] = validation_report_to_api(verification)
    return document


def normalize_simulation_event(event: Mapping[str, Any]) -> dict[str, Any]:
    raw = dict(event)
    payload = raw.get("payload")
    payload_map = payload if isinstance(payload, Mapping) else {}
    phase = raw.get("phase")
    if phase is None:
        for key in ("to_phase", "phase_before", "phase"):
            value = payload_map.get(key)
            if isinstance(value, str):
                phase = value
                break
    return {
        "simulation_id": raw.get("simulation_id"),
        "sequence_number": raw.get("sequence_number"),
        "event_type": raw.get("event_type"),
        "pick_index": raw.get("pick_index"),
        "phase": phase,
        "payload": dict(payload_map),
        "operation": raw.get("operation"),
        "snapshot_ref": raw.get("snapshot_ref"),
        "event_id": raw.get("event_id"),
        "timestamp": raw.get("timestamp"),
    }


def ir_from_document(document: Mapping[str, Any]) -> WeaveIR:
    """Reconstruct and validate a WeaveIR from its canonical JSON document."""
    if not isinstance(document, Mapping):
        raise ValueError("IR document must be an object")

    def _mapping(value: object, name: str) -> Mapping[str, Any]:
        if not isinstance(value, Mapping):
            raise ValueError(f"{name} must be an object")
        return cast("Mapping[str, Any]", value)

    def _seq(value: object, name: str) -> Sequence[Any]:
        if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
            raise ValueError(f"{name} must be a list")
        return value

    source_doc = _mapping(document.get("source"), "source")
    source = SourceInfo(
        grammar_version=str(source_doc.get("grammar_version")),
        source_hash=str(source_doc.get("source_hash")),
        prompt_reference=(
            cast("str | None", source_doc.get("prompt_reference"))
            if source_doc.get("prompt_reference") is not None
            else None
        ),
    )
    yarns_doc = _mapping(document.get("yarn_systems"), "yarn_systems")
    yarn_systems: dict[str, YarnSystemIR] = {}
    for system in ("warp", "weft"):
        yarn_doc = _mapping(yarns_doc.get(system), f"yarn_systems.{system}")
        density = yarn_doc.get("density")
        yarn_systems[system] = YarnSystemIR(
            system=str(yarn_doc.get("system", system)),
            material=cast("str | None", yarn_doc.get("material")),
            colours=tuple(str(item) for item in (yarn_doc.get("colours") or [])),
            colour_repeat=tuple(
                str(item) for item in (yarn_doc.get("colour_repeat") or [])
            ),
            repeat_sequence=tuple(
                str(item) for item in (yarn_doc.get("repeat_sequence") or [])
            ),
            density=cast("Mapping[str, Any] | None", density)
            if isinstance(density, Mapping)
            else None,
        )
    structure_doc = _mapping(document.get("structure"), "structure")
    repeat_doc = _mapping(structure_doc.get("repeat"), "structure.repeat")
    transformations = tuple(
        TransformationIR(
            operation=str(item.get("operation")),
            value=item.get("value"),
        )
        for item in _seq(structure_doc.get("transformations", []), "transformations")
        if isinstance(item, Mapping)
    )
    structure = StructureIR(
        family=str(structure_doc.get("family")),
        variant=cast("str | None", structure_doc.get("variant")),
        parameters=dict(_mapping(structure_doc.get("parameters", {}), "parameters")),
        repeat=RepeatIR(
            warp=int(repeat_doc.get("warp", 0)),
            weft=int(repeat_doc.get("weft", 0)),
        ),
        transformations=transformations,
    )
    inter_doc = _mapping(document.get("interlacement_spec"), "interlacement_spec")
    interlacement = InterlacementSpec(
        rows=int(inter_doc.get("rows", 0)),
        columns=int(inter_doc.get("columns", 0)),
        encoding=str(inter_doc.get("encoding", "warp_over=1")),
    )
    constraints = tuple(
        ConstraintIR(name=str(item.get("name")), value=item.get("value"))
        for item in _seq(document.get("constraints", []), "constraints")
        if isinstance(item, Mapping)
    )
    loom_doc = _mapping(document.get("loom_target"), "loom_target")
    loom_fields = {
        key: value
        for key, value in loom_doc.items()
        if key not in {"profile", "auto"}
    }
    loom_target = LoomTarget(
        profile=cast("str | None", loom_doc.get("profile")),
        auto=bool(loom_doc.get("auto", False)),
        fields=loom_fields,
    )
    provenance_doc = _mapping(document.get("provenance"), "provenance")
    provenance = Provenance(
        compiler_version=str(provenance_doc.get("compiler_version")),
        grammar_version=str(provenance_doc.get("grammar_version")),
        assumptions=tuple(
            str(item) for item in (provenance_doc.get("assumptions") or [])
        ),
        domain_convention=str(
            provenance_doc.get("domain_convention", "warp_over=1")
        ),
    )
    creative_raw = document.get("creative")
    creative = (
        cast("Mapping[str, Any]", creative_raw)
        if isinstance(creative_raw, Mapping) and creative_raw
        else None
    )
    return WeaveIR(
        ir_version=str(document.get("ir_version")),
        design_id=str(document.get("design_id")),
        source=source,
        yarn_systems=yarn_systems,
        structure=structure,
        interlacement_spec=interlacement,
        constraints=constraints,
        loom_target=loom_target,
        provenance=provenance,
        creative=creative,
    )


def parse_design_spec_input(document: Mapping[str, Any]) -> DesignSpec:
    if not isinstance(document, Mapping):
        raise DesignSpecError("DesignSpec input must be an object")
    try:
        return DesignSpec.from_document(dict(document))
    except DesignSpecError:
        # Also accept a candidate document for manual/fallback entry.
        return normalize_design_spec(dict(document))


def parse_pattern_document(document: Mapping[str, Any]) -> PatternArtifact:
    if not isinstance(document, Mapping):
        raise PatternArtifactError("pattern document must be an object")
    cleaned = {
        key: copy.deepcopy(value)
        for key, value in document.items()
        if key in _PATTERN_DOCUMENT_FIELDS and key != "declared_repeat"
    }
    if "matrix" in cleaned:
        try:
            cleaned["matrix"] = matrix_ints_to_rows(cleaned["matrix"])
        except ValueError as error:
            raise PatternArtifactError(str(error)) from error
    artifact = PatternArtifact.from_document(cleaned)
    if not artifact.verify():
        raise PatternArtifactError("pattern artifact failed verification")
    return artifact


def parse_draft_document(document: Mapping[str, Any]) -> DraftArtifact:
    if not isinstance(document, Mapping):
        raise PatternArtifactError("draft document must be an object")
    cleaned = {
        key: copy.deepcopy(value)
        for key, value in document.items()
        if key in _DRAFT_DOCUMENT_FIELDS
    }
    artifact = DraftArtifact.from_document(cleaned)
    if not artifact.verify():
        raise PatternArtifactError("draft artifact failed verification")
    return artifact


_SIMULATION_RESULT_FIELDS = frozenset(
    {
        "artifact_type",
        "schema_version",
        "simulator_version",
        "simulation_id",
        "draft_id",
        "draft_hash",
        "profile_id",
        "profile_version",
        "status",
        "options",
        "state",
        "events",
        "final_matrix",
        "expected_matrix",
        "final_matrix_hash",
        "expected_matrix_hash",
        "matches",
        "simulation_hash",
        "verification",
    }
)
_EVENT_FIELDS = frozenset(
    {
        "schema_version",
        "simulator_version",
        "event_id",
        "simulation_id",
        "sequence_number",
        "timestamp",
        "event_type",
        "pick_index",
        "operation",
        "payload",
        "snapshot_ref",
    }
)
_FINDING_FIELDS = frozenset(
    {
        "rule_id",
        "category",
        "severity",
        "message",
        "expected",
        "actual",
        "coordinates",
        "span",
        "boundary_crossing",
        "evidence",
        "suggested_action",
        "inconclusive",
        "total_occurrences",
    }
)
_REPORT_FIELDS = frozenset(
    {
        "artifact_type",
        "schema_version",
        "report_id",
        "report_hash",
        "artifact_hash",
        "scope",
        "status",
        "summary",
        "findings",
        "validator_version",
        "rule_set_version",
        "rule_set_hash",
        "boundary",
        "constraints",
        "options",
        "rules_evaluated",
        "created_at",
    }
)


def _sanitize_finding_for_core(finding: Mapping[str, Any]) -> dict[str, Any]:
    cleaned = {
        key: copy.deepcopy(value)
        for key, value in finding.items()
        if key in _FINDING_FIELDS
    }
    if "suggested_action" not in cleaned and "suggestion" in finding:
        cleaned["suggested_action"] = finding.get("suggestion")
    if "category" not in cleaned:
        category = finding.get("category")
        if not isinstance(category, str):
            cleaned["category"] = str(finding.get("category", "system"))
    coordinates = cleaned.get("coordinates")
    if isinstance(coordinates, list):
        normalized_coords = []
        for item in coordinates:
            if isinstance(item, Mapping) and "pick" in item and "end" in item:
                normalized_coords.append({"pick": item["pick"], "end": item["end"]})
            else:
                normalized_coords.append(item)
        cleaned["coordinates"] = normalized_coords
    return cleaned


def _sanitize_report_for_core(report: Mapping[str, Any]) -> dict[str, Any]:
    cleaned = {
        key: copy.deepcopy(value)
        for key, value in report.items()
        if key in _REPORT_FIELDS
    }
    findings = cleaned.get("findings")
    if isinstance(findings, list):
        cleaned["findings"] = [
            _sanitize_finding_for_core(item) for item in findings if isinstance(item, Mapping)
        ]
    return cleaned


def _sanitize_event_for_core(
    event: Mapping[str, Any], result_doc: Mapping[str, Any]
) -> dict[str, Any]:
    cleaned = {
        key: copy.deepcopy(value)
        for key, value in event.items()
        if key in _EVENT_FIELDS
    }
    cleaned.setdefault("schema_version", "1.0")
    cleaned.setdefault(
        "simulator_version",
        str(result_doc.get("simulator_version", "0.1.0")),
    )
    if "simulation_id" not in cleaned and "simulation_id" in result_doc:
        cleaned["simulation_id"] = result_doc["simulation_id"]
    payload = cleaned.get("payload")
    if not isinstance(payload, Mapping):
        cleaned["payload"] = {}
    return cleaned


def parse_simulation_document(document: Mapping[str, Any]) -> SimulationResult:
    """Parse either a canonical stored result doc or an API simulation doc."""
    if not isinstance(document, Mapping):
        raise ValueError("simulation result document must be an object")
    cleaned = {
        key: copy.deepcopy(value)
        for key, value in document.items()
        if key in _SIMULATION_RESULT_FIELDS
    }
    for matrix_key in ("final_matrix", "expected_matrix"):
        if matrix_key in cleaned:
            try:
                cleaned[matrix_key] = matrix_ints_to_rows(cleaned[matrix_key])
            except ValueError as error:
                raise ValueError(f"{matrix_key} is invalid: {error}") from error
    raw_events = cleaned.get("events")
    if isinstance(raw_events, list):
        cleaned["events"] = [
            _sanitize_event_for_core(event, cleaned)
            for event in raw_events
            if isinstance(event, Mapping)
        ]
    raw_verification = cleaned.get("verification")
    if isinstance(raw_verification, Mapping):
        cleaned["verification"] = _sanitize_report_for_core(raw_verification)
    result = SimulationResult.from_document(cleaned)
    if not result.verify():
        raise ValueError("simulation result failed verification")
    return result


def core_error_to_api_error(error: BaseException, *, stage: str) -> ApiError:
    """Map deterministic core exceptions to the stable API error envelope."""
    if isinstance(error, DraftCapabilityError):
        details = dict(error.to_document())
        document = error.to_document()
        findings = [
            normalize_finding(
                {
                    "rule_id": error.code.value,
                    "severity": "error",
                    "message": error.message,
                    "expected": list(error.expected),
                    "actual": error.actual,
                    "suggestion": (
                        "Use a loom profile with sufficient capacity or simplify "
                        "the design."
                    ),
                }
            )
        ]
        return ApiError(
            422,
            "CAPABILITY_SHORTAGE",
            error.message,
            stage=stage,
            details=document,
            findings=findings,
        )
    if isinstance(error, PatternError):
        document = {
            "core_code": error.code.value,
            "expected": list(error.expected),
            "actual": error.actual,
        }
        findings = [
            normalize_finding(
                {
                    "rule_id": error.code.value,
                    "severity": "error",
                    "message": error.message,
                    "expected": list(error.expected),
                    "actual": error.actual,
                }
            )
        ]
        return ApiError(
            422,
            error.code.value,
            error.message,
            stage=stage,
            details=document,
            findings=findings,
        )
    if isinstance(error, DraftError):
        core_code = getattr(getattr(error, "code", None), "value", None)
        details: dict[str, Any] = {
            "core_code": core_code or "DRAFT_ERROR",
            "expected": list(getattr(error, "expected", ())),
            "actual": getattr(error, "actual", None),
        }
        report = getattr(error, "report", None)
        findings: list[dict[str, Any]] = []
        if isinstance(report, ValidationReport):
            details["report_id"] = report.report_id
            details["report_hash"] = report.report_hash()
            findings = normalize_findings(
                [finding.to_document() for finding in report.findings]
            )
        if not findings:
            findings = normalize_findings(
                [
                    {
                        "rule_id": core_code or "DRAFT_ERROR",
                        "severity": "error",
                        "message": error.message,
                        "expected": list(getattr(error, "expected", ())),
                        "actual": getattr(error, "actual", None),
                    }
                ]
            )
        return ApiError(
            422,
            core_code or "DRAFT_ERROR",
            error.message,
            stage=stage,
            details=details,
            findings=findings,
        )
    if isinstance(error, DesignSpecError):
        return ApiError(
            422,
            "DESIGN_SPEC_INVALID",
            error.message,
            stage=stage,
            details={
                "core_code": getattr(getattr(error, "code", None), "value", None),
                "actual": getattr(error, "actual", None),
            },
            findings=normalize_findings(
                [
                    {
                        "rule_id": "DESIGN_SPEC_INVALID",
                        "severity": "error",
                        "message": error.message,
                        "actual": getattr(error, "actual", None),
                    }
                ]
            ),
        )
    if isinstance(error, EmitterError):
        return ApiError(
            422,
            "DSL_EMIT_ERROR",
            error.message,
            stage=stage,
            details={
                "core_code": getattr(getattr(error, "code", None), "value", None),
                "expected": list(error.expected),
                "actual": error.actual,
            },
            findings=normalize_findings(
                [
                    {
                        "rule_id": "DSL_EMIT_ERROR",
                        "severity": "error",
                        "message": error.message,
                        "expected": list(error.expected),
                        "actual": error.actual,
                    }
                ]
            ),
        )
    if isinstance(error, LanguageError):
        return ApiError(
            422,
            getattr(getattr(error, "code", None), "value", None) or "LANGUAGE_ERROR",
            error.message,
            stage=stage,
            details={"expected": list(error.expected), "actual": error.actual},
            findings=normalize_findings(
                [
                    {
                        "rule_id": "LANGUAGE_ERROR",
                        "severity": "error",
                        "message": error.message,
                        "expected": list(error.expected),
                        "actual": error.actual,
                    }
                ]
            ),
        )
    if isinstance(error, DesignError):
        return ApiError(
            422,
            error.code,
            error.message,
            stage=stage,
            details=dict(error.details),
            findings=normalize_findings(
                [
                    {
                        "rule_id": error.code,
                        "severity": "error",
                        "message": error.message,
                    }
                ]
            ),
        )
    if isinstance(error, (ValidationError, ValidationReportError)):
        return ApiError(
            422,
            "VALIDATION_ERROR",
            str(error),
            stage=stage,
            details={},
            findings=normalize_findings(
                [
                    {
                        "rule_id": "VALIDATION_ERROR",
                        "severity": "error",
                        "message": str(error),
                    }
                ]
            ),
        )
    if isinstance(error, PatternArtifactError):
        return ApiError(
            422,
            "PATTERN_INVALID_ARTIFACT",
            str(error),
            stage=stage,
            details={},
            findings=normalize_findings(
                [
                    {
                        "rule_id": "PATTERN_INVALID_ARTIFACT",
                        "severity": "error",
                        "message": str(error),
                    }
                ]
            ),
        )
    if isinstance(error, SimulationError):
        return ApiError(
            422,
            getattr(getattr(error, "code", None), "value", None) or "SIMULATION_ERROR",
            error.message,
            stage=stage,
            details={"expected": list(error.expected), "actual": error.actual},
            findings=normalize_findings(
                [
                    {
                        "rule_id": "SIMULATION_ERROR",
                        "severity": "error",
                        "message": error.message,
                        "expected": list(error.expected),
                        "actual": error.actual,
                    }
                ]
            ),
        )
    if isinstance(error, DraftProfileError):
        return ApiError(422, "DRAFT_PROFILE_INVALID", error.message, stage=stage)
    if isinstance(error, DraftVerificationError):
        return ApiError(422, "DRAFT_VERIFICATION_FAILED", error.message, stage=stage)
    return ApiError(500, "INTERNAL_ERROR", "Internal server error.", stage=stage)


__all__ = [
    "MEDIA_JSON",
    "core_error_to_api_error",
    "diagnostics_to_findings",
    "draft_artifact_to_api_doc",
    "ir_from_document",
    "matrix_ints_to_rows",
    "normalize_finding",
    "normalize_findings",
    "normalize_simulation_event",
    "parse_design_spec_input",
    "parse_draft_document",
    "parse_pattern_document",
    "parse_simulation_document",
    "pattern_artifact_to_api_doc",
    "pattern_artifact_to_stored_doc",
    "pattern_rows_to_ints",
    "simulation_result_to_api_doc",
    "validation_report_to_api",
]
