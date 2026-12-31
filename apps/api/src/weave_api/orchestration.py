"""Design pipeline orchestration and persisted DesignRun response assembly.

Only deterministic core components are used (BaselineAdapter + DesignSession).
No SLM/ML provider is called in R1 API request paths. Every produced artifact is
stored immutably in the content-addressed artifact store and linked to a new
version row. Failed/clarify/unsupported requests never create downstream
executable artifacts (draft/simulation/pattern if the stage was never reached).
"""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from weave_design import PREVIEW_SCHEMA_VERSION, DesignSession, render_preview_svg
from weave_domain.canonical import sha256_hex
from weave_language import BaselineAdapter
from weave_simulator import SimulatorOptions

from weave_api.artifacts import (
    MEDIA_SVG,
    ArtifactObject,
    ArtifactService,
)
from weave_api.config import Settings
from weave_api.db.models import (
    Design,
    DesignRequest,
    DesignVersion,
    ModelRun,
    OperationRecord,
)
from weave_api.domain_io import (
    normalize_finding,
    normalize_findings,
    normalize_simulation_event,
    pattern_rows_to_ints,
    validation_report_to_api,
)
from weave_api.errors import ApiError
from weave_api.idempotency import (
    hash_request,
    lookup_idempotency,
    response_from_key,
    save_idempotency,
    validate_idempotency_key,
)
from weave_api.metrics import Metrics
from weave_api.naming import derived_design_name, effective_design_name, is_auto_name
from weave_api.persistence import (
    artifact_summary_from_object,
    register_compilation_artifact,
    register_draft_artifact,
    register_pattern_artifact,
    register_validation_report,
    register_weave_program,
)
from weave_api.simulation_manager import SimulationManager
from weave_api.util import iso_utc, new_id, utcnow

ACCEPTED_STATUSES = frozenset({"ok", "limited"})
_OPERATION_ACTIVE = frozenset({"queued", "running"})


def guardrails_document(settings: Settings) -> dict[str, Any]:
    return {
        "mode": "deterministic_baseline",
        "deterministic": True,
        "slm_used": False,
        "model_adapter": "BaselineAdapter",
        "model_provider": "deterministic",
        "prompt_logging": "disabled",
        "prompt_in_exports_default": False,
        "artifact_immutability": "sha256-content-addressed",
        "trust_boundary": (
            "local/trusted single-user R1; authentication is required before "
            "any untrusted/public exposure"
        ),
        "max_prompt_chars": settings.max_prompt_chars,
        "max_dsl_chars": settings.max_dsl_chars,
        "max_matrix_dimension": settings.max_matrix_dimension,
        "schema_version": "1.0",
    }


def _artifact_summary(obj: ArtifactObject) -> dict[str, Any]:
    summary = artifact_summary_from_object(obj)
    return summary


def _stored_pattern_to_api(document: Mapping[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(dict(document))
    matrix = result.get("matrix")
    if (
        isinstance(matrix, Sequence)
        and not isinstance(matrix, (str, bytes))
        and matrix
        and isinstance(matrix[0], str)
    ):
        result["matrix"] = pattern_rows_to_ints(list(matrix))
    declared = result.get("repeat")
    if isinstance(declared, Mapping):
        result["declared_repeat"] = dict(declared)
        result["repeat"] = dict(declared)
    result.setdefault("rows", len(result.get("matrix") or []))
    result.setdefault(
        "columns", len(result["matrix"][0]) if result.get("matrix") else 0
    )
    result["ok"] = True
    return result


def _stored_simulation_to_api(document: Mapping[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(dict(document))
    raw_final = result.get("final_matrix")
    if (
        isinstance(raw_final, Sequence)
        and not isinstance(raw_final, (str, bytes))
        and raw_final
        and isinstance(raw_final[0], str)
    ):
        result["final_matrix"] = pattern_rows_to_ints(list(raw_final))
    raw_expected = result.get("expected_matrix")
    if (
        isinstance(raw_expected, Sequence)
        and not isinstance(raw_expected, (str, bytes))
        and raw_expected
        and isinstance(raw_expected[0], str)
    ):
        result["expected_matrix"] = pattern_rows_to_ints(list(raw_expected))
    raw_events = result.get("events")
    if isinstance(raw_events, list):
        result["events"] = [normalize_simulation_event(event) for event in raw_events]
    else:
        result["events"] = []
    verification = result.get("verification")
    verification_ok = False
    if isinstance(verification, Mapping):
        result["verification"] = validation_report_to_api(verification)
        verification_ok = result["verification"].get("status") == "valid"
    status = result.get("status")
    matches = result.get("matches")
    result["ok"] = bool(status == "completed" and matches is True and verification_ok)
    result.setdefault("final_matrix_hash", None)
    result.setdefault("simulation_hash", None)
    result.setdefault("state", None)
    return result


def _stored_draft_to_api(
    document: Mapping[str, Any], verification_status: str | None
) -> dict[str, Any]:
    result = copy.deepcopy(dict(document))
    if verification_status is not None:
        result["verification_status"] = verification_status
    else:
        result.setdefault("verification_status", None)
    result.setdefault("draft_id", None)
    result.setdefault("draft_hash", None)
    result.setdefault("pattern_hash", None)
    result.setdefault("threading", None)
    result.setdefault("tie_up", None)
    result.setdefault("treadling", None)
    result.setdefault("lift_plan", None)
    return result


class Orchestrator:
    def __init__(
        self,
        settings: Settings,
        artifacts: ArtifactService,
        simulation_manager: SimulationManager,
        metrics: Metrics | None = None,
    ) -> None:
        self.settings = settings
        self.artifacts = artifacts
        self.simulation_manager = simulation_manager
        self.metrics = metrics or Metrics()

    # ------------------------------------------------------------------
    # Designs
    # ------------------------------------------------------------------
    def _latest_version(self, session: Session, design_id: str) -> DesignVersion | None:
        return session.scalar(
            select(DesignVersion)
            .where(DesignVersion.design_id == design_id)
            .order_by(DesignVersion.version_number.desc())
            .limit(1)
        )

    def _latest_accepted_version(
        self, session: Session, design_id: str
    ) -> DesignVersion | None:
        return session.scalar(
            select(DesignVersion)
            .where(
                DesignVersion.design_id == design_id,
                DesignVersion.status.in_(sorted(ACCEPTED_STATUSES)),
            )
            .order_by(DesignVersion.version_number.desc())
            .limit(1)
        )

    def _display_name_for_version(
        self,
        session: Session,
        design: Design,
        version: DesignVersion | None,
    ) -> str:
        if version is None:
            return design.name
        request = session.get(DesignRequest, version.request_id)
        spec = self._load_artifact_json(session, version.design_spec_object_hash)
        prompt = request.prompt if request is not None else ""
        return effective_design_name(design.name, spec, prompt, version.status)

    def _design_summary(
        self,
        session: Session,
        design: Design,
        *,
        include_latest_run: bool = True,
    ) -> dict[str, Any]:
        latest = self._latest_version(session, design.id)
        accepted = self._latest_accepted_version(session, design.id)
        run = (
            self.build_design_run(session, latest)
            if latest is not None and include_latest_run
            else None
        )
        display_name = self._display_name_for_version(session, design, latest)
        created = iso_utc(design.created_at)
        updated = iso_utc(design.updated_at)
        return {
            "design_id": design.id,
            "id": design.id,
            "name": design.name,
            "display_name": display_name,
            "design": {
                "id": design.id,
                "name": design.name,
                "display_name": display_name,
                "created_at": created,
                "updated_at": updated,
            },
            "created_at": created,
            "updated_at": updated,
            "latest_version_id": latest.id if latest is not None else None,
            "latest_version_number": latest.version_number if latest is not None else None,
            "latest_status": latest.status if latest is not None else None,
            "latest_accepted_version_id": accepted.id if accepted is not None else None,
            "latest_run": run,
        }

    def create_design(
        self, session: Session, name: str, *, idempotency_key: str | None = None
    ) -> tuple[dict[str, Any], int]:
        key = validate_idempotency_key(idempotency_key)
        scope = "design_create"
        request_hash = hash_request({"name": name})
        if key:
            hit = lookup_idempotency(session, scope, key, request_hash)
            if hit is not None:
                return response_from_key(hit), hit.status_code
        now = utcnow()
        design = Design(id=new_id("dsg"), name=name, created_at=now, updated_at=now)
        session.add(design)
        session.flush()
        response = self._design_summary(session, design)
        if key:
            save_idempotency(
                session, scope, key, request_hash, 201, response, resource_id=design.id
            )
        self.metrics.inc("designs_created")
        self.metrics.stage("design", "ok")
        return response, 201

    def get_design(
        self, session: Session, design_id: str, *, version_id: str | None = None
    ) -> dict[str, Any]:
        design = session.get(Design, design_id)
        if design is None:
            raise ApiError(
                404,
                "NOT_FOUND",
                "Design not found.",
                stage="design",
                details={"design_id": design_id},
            )
        response = self._design_summary(session, design, include_latest_run=False)
        if version_id is not None:
            version = session.get(DesignVersion, version_id)
            if version is None or version.design_id != design_id:
                raise ApiError(
                    404,
                    "NOT_FOUND",
                    "Design version not found.",
                    stage="design",
                    details={"design_id": design_id, "version_id": version_id},
                )
            response["selected_version_id"] = version_id
            response["latest_run"] = self.build_design_run(session, version)
        else:
            latest = self._latest_version(session, design_id)
            response["latest_run"] = (
                self.build_design_run(session, latest) if latest is not None else None
            )
        return response

    def list_designs(
        self, session: Session, *, limit: int = 100, offset: int = 0
    ) -> dict[str, Any]:
        capped = max(1, min(limit, 200))
        total = session.scalar(select(func.count()).select_from(Design)) or 0
        rows = session.scalars(
            select(Design)
            .order_by(Design.updated_at.desc(), Design.created_at.desc())
            .offset(max(0, offset))
            .limit(capped)
        ).all()
        designs = []
        for design in rows:
            summary = self._design_summary(session, design, include_latest_run=False)
            latest = self._latest_version(session, design.id)
            summary["latest_run_summary"] = (
                {
                    "version_id": latest.id,
                    "version_number": latest.version_number,
                    "status": latest.status,
                    "ok": latest.ok,
                    "pattern_hash": latest.pattern_hash,
                    "draft_hash": latest.draft_hash,
                    "simulation_id": latest.simulation_id,
                    "created_at": iso_utc(latest.created_at),
                }
                if latest is not None
                else None
            )
            designs.append(summary)
        return {"designs": designs, "count": len(designs), "total": total}

    def get_versions(self, session: Session, design_id: str) -> dict[str, Any]:
        design = session.get(Design, design_id)
        if design is None:
            raise ApiError(404, "NOT_FOUND", "Design not found.", stage="design")
        versions = session.scalars(
            select(DesignVersion)
            .where(DesignVersion.design_id == design_id)
            .order_by(DesignVersion.version_number.asc())
        ).all()
        summaries = []
        for version in versions:
            request = session.get(DesignRequest, version.request_id)
            summaries.append(
                {
                    "version_id": version.id,
                    "version_number": version.version_number,
                    "status": version.status,
                    "ok": version.ok,
                    "accepted": version.status in ACCEPTED_STATUSES,
                    "prompt_hash": request.prompt_hash if request else None,
                    "design_spec_hash": version.design_spec_hash,
                    "ir_hash": version.ir_hash,
                    "pattern_id": version.pattern_id,
                    "pattern_hash": version.pattern_hash,
                    "draft_id": version.draft_id,
                    "draft_hash": version.draft_hash,
                    "simulation_id": version.simulation_id,
                    "simulation_hash": version.simulation_hash,
                    "preview_id": version.preview_id,
                    "artifact_count": len(version.artifacts_json or []),
                    "created_at": iso_utc(version.created_at),
                }
            )
        latest = versions[-1] if versions else None
        accepted = self._latest_accepted_version(session, design_id)
        return {
            "design_id": design_id,
            "versions": summaries,
            "count": len(summaries),
            "latest_version_id": latest.id if latest else None,
            "latest_accepted_version_id": accepted.id if accepted else None,
        }

    def get_design_artifacts(self, session: Session, design_id: str) -> dict[str, Any]:
        design = session.get(Design, design_id)
        if design is None:
            raise ApiError(404, "NOT_FOUND", "Design not found.", stage="design")
        versions = session.scalars(
            select(DesignVersion)
            .where(DesignVersion.design_id == design_id)
            .order_by(DesignVersion.version_number.asc())
        ).all()
        version_items: list[dict[str, Any]] = []
        seen: dict[str, dict[str, Any]] = {}
        for version in versions:
            artifacts = list(version.artifacts_json or [])
            for item in artifacts:
                if isinstance(item, dict) and isinstance(item.get("hash"), str):
                    digest = item["hash"]
                    if digest not in seen:
                        entry = dict(item)
                        entry.setdefault("artifact_type", "unknown")
                        entry.setdefault("media_type", "application/octet-stream")
                        entry.setdefault("size_bytes", 0)
                        entry.setdefault("uri", f"artifact://sha256/{digest}")
                        entry["version_id"] = version.id
                        seen[digest] = entry
            version_items.append(
                {
                    "version_id": version.id,
                    "version_number": version.version_number,
                    "status": version.status,
                    "ok": version.ok,
                    "accepted": version.status in ACCEPTED_STATUSES,
                    "artifacts": artifacts,
                    "created_at": iso_utc(version.created_at),
                }
            )
        latest = self._latest_version(session, design_id)
        return {
            "design_id": design_id,
            "versions": version_items,
            "artifacts": list(seen.values()),
            "count": len(seen),
            "latest_version_id": latest.id if latest else None,
        }

    # ------------------------------------------------------------------
    # DesignRun reconstruction
    # ------------------------------------------------------------------
    def _load_artifact_json(self, session: Session, digest: str | None) -> Any:
        if not digest:
            return None
        document, _ = self.artifacts.get_json(session, digest)
        return document

    def _load_artifact_text(self, session: Session, digest: str | None) -> str | None:
        if not digest:
            return None
        text, _ = self.artifacts.get_text(session, digest)
        return text

    def build_design_run(self, session: Session, version: DesignVersion) -> dict[str, Any]:
        design = session.get(Design, version.design_id)
        request = session.get(DesignRequest, version.request_id)
        design_spec = self._load_artifact_json(session, version.design_spec_object_hash)
        dsl_source = self._load_artifact_text(session, version.dsl_object_hash)
        ir = self._load_artifact_json(session, version.ir_object_hash)
        stored_pattern = self._load_artifact_json(session, version.pattern_object_hash)
        pattern = _stored_pattern_to_api(stored_pattern) if stored_pattern else None

        validation: dict[str, Any] | None = None
        validation_doc = self._load_artifact_json(
            session, version.validation_pattern_object_hash
        )
        if validation_doc is not None:
            validation = validation_report_to_api(validation_doc)

        draft: dict[str, Any] | None = None
        stored_draft = self._load_artifact_json(session, version.draft_object_hash)
        if stored_draft is not None:
            verification_status: str | None = None
            draft_validation_doc = self._load_artifact_json(
                session, version.validation_draft_object_hash
            )
            if isinstance(draft_validation_doc, Mapping):
                raw_status = draft_validation_doc.get("status")
                if isinstance(raw_status, str):
                    verification_status = raw_status
            draft = _stored_draft_to_api(stored_draft, verification_status)

        simulation: dict[str, Any] | None = None
        stored_simulation = self._load_artifact_json(session, version.simulation_object_hash)
        if stored_simulation is not None:
            simulation = _stored_simulation_to_api(stored_simulation)

        preview = self._load_artifact_json(session, version.preview_object_hash)
        preview_svg = self._load_artifact_text(session, version.preview_svg_object_hash)

        artifacts = []
        for item in version.artifacts_json or []:
            if not isinstance(item, Mapping):
                continue
            artifacts.append(
                {
                    "hash": item.get("hash"),
                    "artifact_type": item.get("artifact_type", "unknown"),
                    "media_type": item.get("media_type", "application/octet-stream"),
                    "size_bytes": item.get("size_bytes", 0),
                    "uri": item.get("uri"),
                    "created_at": item.get("created_at"),
                    "schema_version": item.get("schema_version"),
                    "source_id": item.get("source_id"),
                }
            )
        error: dict[str, Any] | None = None
        if isinstance(version.error_json, Mapping):
            raw_error = dict(version.error_json)
            error = {
                "code": raw_error.get("code", "PIPELINE_FAILED"),
                "message": raw_error.get("message", "Design pipeline failed."),
                "stage": raw_error.get("stage", "pipeline"),
                "details": raw_error.get("details") or {},
                "findings": normalize_findings(raw_error.get("findings")),
                "correlation_id": raw_error.get("correlation_id"),
            }
        return {
            "design_id": version.design_id,
            "version_id": version.id,
            "version_number": version.version_number,
            "display_name": effective_design_name(
                design.name if design is not None else "",
                design_spec,
                request.prompt if request is not None else "",
                version.status,
            ),
            "prompt": request.prompt if request is not None else "",
            "status": version.status,
            "ok": bool(version.ok),
            "design_spec": design_spec,
            "dsl_source": dsl_source,
            "ir": ir,
            "ir_hash": version.ir_hash,
            "pattern": pattern,
            "validation": validation,
            "draft": draft,
            "simulation": simulation,
            "preview": preview,
            "preview_svg": preview_svg,
            "clarifications": list(version.clarifications_json or []),
            "unsupported": list(version.unsupported_json or []),
            "limitations": list(version.limitations_json or []),
            "history": list(version.history_json or []),
            "artifacts": artifacts,
            "guardrails": guardrails_document(self.settings),
            "error": error,
            "created_at": iso_utc(version.created_at),
        }

    # ------------------------------------------------------------------
    # Request execution
    # ------------------------------------------------------------------
    def _add_artifact(
        self,
        session: Session,
        collection: dict[str, dict[str, Any]],
        obj: ArtifactObject,
    ) -> None:
        if obj.hash in collection:
            return
        # Refresh metadata from DB identity map (dedupe may have updated it).
        stored = session.get(ArtifactObject, obj.hash) or obj
        collection[obj.hash] = _artifact_summary(stored)

    def _stage_metrics(self, result_status: str, session_result: Any) -> None:
        state = session_result.state.value
        nlp_outcome = (
            "ok"
            if state in {"interpreted", "validated", "realized", "completed"}
            else result_status
        )
        self.metrics.stage("nlp", nlp_outcome)
        if session_result.dsl_source:
            self.metrics.stage("dsl", "ok")
        if session_result.ir is not None:
            self.metrics.stage("compiler", "ok")
        if session_result.realization is not None:
            self.metrics.stage("pattern", "ok")
            if session_result.realization.validation is not None:
                self.metrics.stage(
                    "validation",
                    "ok" if session_result.realization.validation.ok else "invalid",
                )
            if session_result.realization.draft_result is not None:
                self.metrics.stage("draft", "ok")
            if session_result.realization.simulation is not None:
                self.metrics.stage(
                    "simulation",
                    "ok" if session_result.realization.simulation.ok else "failed",
                )
        if session_result.preview is not None:
            self.metrics.stage("preview", "ok")
        if session_result.gateway_result is not None:
            self.metrics.inc("model_calls")

    def _build_failure_error(
        self,
        session_result: Any,
        *,
        correlation_id: str | None,
    ) -> dict[str, Any]:
        limitations = [item.to_document() for item in session_result.limitations]
        findings: list[dict[str, Any]] = []
        realization = session_result.realization
        if (
            realization is not None
            and realization.validation is not None
            and not realization.validation.ok
        ):
            findings = normalize_findings(
                [finding.to_document() for finding in realization.validation.findings]
            )
        if not findings:
            findings = [
                normalize_finding(
                    {
                        "rule_id": str(item.get("code", "PIPELINE_FAILED")),
                        "severity": str(item.get("severity", "error")),
                        "message": str(item.get("message", "Design pipeline limitation")),
                        "suggestion": item.get("alternative"),
                    }
                )
                for item in limitations
                if isinstance(item, Mapping)
            ]
        stage = "pipeline"
        for item in limitations:
            if isinstance(item, Mapping) and isinstance(item.get("scope"), str):
                stage = item["scope"]
                break
        code = session_result.error_code or "PIPELINE_FAILED"
        message = session_result.error or "Design pipeline did not complete."
        gateway_error_codes: list[str] = []
        if session_result.gateway_result is not None:
            gateway_error_codes = list(session_result.gateway_result.error_codes)
            if not session_result.error_code and gateway_error_codes:
                code = gateway_error_codes[0]
        details: dict[str, Any] = {
            "limitations": limitations,
            "error_codes": gateway_error_codes,
        }
        if realization is not None and realization.validation is not None:
            details["report_id"] = realization.validation.report_id
            details["report_hash"] = realization.validation.report_hash()
        return {
            "code": code,
            "message": message,
            "stage": stage,
            "details": details,
            "findings": findings,
            "correlation_id": correlation_id,
        }

    def execute_design_request(
        self,
        session: Session,
        design_id: str,
        prompt: str,
        *,
        idempotency_key: str | None = None,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        key = validate_idempotency_key(idempotency_key)
        design = session.get(Design, design_id)
        if design is None:
            raise ApiError(
                404,
                "NOT_FOUND",
                "Design not found.",
                stage="design",
                details={"design_id": design_id},
            )
        scope = f"design_request:{design_id}"
        request_hash = hash_request({"prompt": prompt})
        if key:
            hit = lookup_idempotency(session, scope, key, request_hash)
            if hit is not None:
                return response_from_key(hit)

        previous_latest = self._latest_version(session, design_id)
        previous_derived: str | None = None
        if previous_latest is not None:
            previous_request = session.get(DesignRequest, previous_latest.request_id)
            previous_spec = self._load_artifact_json(
                session, previous_latest.design_spec_object_hash
            )
            previous_derived = derived_design_name(
                previous_spec,
                previous_request.prompt if previous_request is not None else "",
                previous_latest.status,
            )

        version_number = (
            session.scalar(
                select(func.max(DesignVersion.version_number)).where(
                    DesignVersion.design_id == design_id
                )
            )
            or 0
        ) + 1
        now = utcnow()
        request_id = new_id("req")
        version_id = new_id("ver")

        design_session = DesignSession()
        result = design_session.submit(prompt, BaselineAdapter())
        status_map = {
            "completed": result.status,
            "awaiting_clarification": "clarify",
            "unsupported": "unsupported",
            "failed": "failed",
        }
        status = status_map.get(result.state.value, result.status)
        if status not in {"ok", "limited", "clarify", "unsupported", "failed"}:
            status = "failed"
        ok = status in ACCEPTED_STATUSES and bool(result.ok)

        spec = result.design_spec
        spec_doc = spec.to_document() if spec is not None else None
        gateway_result = result.gateway_result
        model_run = gateway_result.model_run if gateway_result is not None else None
        prompt_hash = (
            gateway_result.prompt_hash
            if gateway_result is not None and gateway_result.prompt_hash
            else sha256_hex({"prompt": prompt})
        )
        clarifications = [item.to_document() for item in result.clarifications]
        unsupported = [item.to_document() for item in result.unsupported]
        limitations = [item.to_document() for item in result.limitations]
        history = [item.to_document() for item in result.history]

        design_request = DesignRequest(
            id=request_id,
            design_id=design_id,
            prompt=prompt,
            prompt_hash=prompt_hash,
            normalized_spec_json=spec_doc,
            assumptions_json=(
                list(spec_doc.get("assumptions") or [])
                if isinstance(spec_doc, Mapping)
                else None
            ),
            clarifications_json=clarifications,
            unsupported_json=unsupported,
            status=status,
            model_run_id=model_run.run_id if model_run is not None else None,
            idempotency_key=key,
            created_at=now,
        )
        session.add(design_request)
        session.flush()

        version = DesignVersion(
            id=version_id,
            design_id=design_id,
            request_id=request_id,
            version_number=version_number,
            status=status,
            ok=ok,
            created_at=now,
        )
        session.add(version)
        session.flush()

        if model_run is not None:
            existing_run = session.get(ModelRun, model_run.run_id)
            if existing_run is None:
                existing_run = ModelRun(
                    id=model_run.run_id,
                    design_version_id=version_id,
                    model_id=model_run.model_id,
                    model_version=model_run.model_version,
                    adapter_version=model_run.adapter_version,
                    prompt_template_version=model_run.prompt_template_version,
                    decoding_json=dict(model_run.decoding_config),
                    input_hash=model_run.input_hash,
                    output_hash=model_run.output_hash,
                    latency_ms=model_run.latency_ms,
                    provider=model_run.info.provider,
                    attempt=model_run.attempt,
                    run_json=model_run.to_document(),
                    created_at=now,
                )
                session.add(existing_run)
                session.flush()
            elif existing_run.design_version_id is None:
                existing_run.design_version_id = version_id
            version.model_run_id = model_run.run_id

        artifact_map: dict[str, dict[str, Any]] = {}

        # 1. DesignSpec (even for clarify/unsupported/failed requests).
        if spec is not None:
            obj = self.artifacts.put_json(
                session,
                spec.to_document(),
                artifact_type="design_spec",
                schema_version=spec.schema_version,
                source_id=spec.design_spec_id,
            )
            version.design_spec_object_hash = obj.hash
            version.design_spec_hash = spec.content_hash()
            self._add_artifact(session, artifact_map, obj)
            design_request.normalized_spec_json = spec.to_document()

        program_row = None
        compilation_row = None
        if result.dsl_source:
            program_row, dsl_obj = register_weave_program(
                session,
                self.artifacts,
                result.dsl_source,
                design_id=design_id,
                design_version_id=version_id,
                design_request_id=request_id,
                grammar_version=(
                    result.ir.source.grammar_version if result.ir is not None else "1.0"
                ),
            )
            version.dsl_object_hash = dsl_obj.hash
            self._add_artifact(session, artifact_map, dsl_obj)
        if result.ir is not None and result.dsl_source:
            compilation_row, ir_obj = register_compilation_artifact(
                session,
                self.artifacts,
                result.ir,
                program_id=program_row.id if program_row is not None else None,
                design_version_id=version_id,
            )
            version.ir_object_hash = ir_obj.hash
            version.ir_hash = result.ir.content_hash()
            self._add_artifact(session, artifact_map, ir_obj)

        realization = result.realization
        draft_row = None
        if realization is not None:
            base_pattern = realization.lowering.base_pattern
            lowered_pattern = realization.lowering.pattern
            same_pattern = base_pattern.artifact_hash() == lowered_pattern.artifact_hash()
            if not same_pattern:
                _, base_obj, _ = register_pattern_artifact(
                    session,
                    self.artifacts,
                    base_pattern,
                    design_version_id=version_id,
                    compilation_id=compilation_row.id if compilation_row else None,
                    artifact_type="pattern_base",
                )
                version.pattern_base_object_hash = base_obj.hash
                self._add_artifact(session, artifact_map, base_obj)
            _, pattern_obj, _ = register_pattern_artifact(
                session,
                self.artifacts,
                lowered_pattern,
                design_version_id=version_id,
                compilation_id=compilation_row.id if compilation_row else None,
                artifact_type="pattern",
            )
            version.pattern_object_hash = pattern_obj.hash
            if same_pattern:
                version.pattern_base_object_hash = pattern_obj.hash
            version.pattern_id = lowered_pattern.pattern_id
            version.pattern_hash = lowered_pattern.artifact_hash()
            self._add_artifact(session, artifact_map, pattern_obj)

            if realization.validation is not None:
                val_row, val_obj, _ = register_validation_report(
                    session,
                    self.artifacts,
                    realization.validation,
                    design_version_id=version_id,
                )
                version.validation_pattern_object_hash = val_obj.hash
                version.report_id = val_row.id
                version.report_hash = val_row.report_hash
                self._add_artifact(session, artifact_map, val_obj)

            draft_result = realization.draft_result
            if draft_result is not None:
                draft = draft_result.draft
                draft_row, draft_obj, _ = register_draft_artifact(
                    session,
                    self.artifacts,
                    draft,
                    design_version_id=version_id,
                )
                version.draft_object_hash = draft_obj.hash
                version.draft_id = draft.draft_id
                version.draft_hash = draft.artifact_hash()
                self._add_artifact(session, artifact_map, draft_obj)
                _, draft_report_obj, _ = register_validation_report(
                    session,
                    self.artifacts,
                    draft_result.verification,
                    design_version_id=version_id,
                )
                version.validation_draft_object_hash = draft_report_obj.hash
                self._add_artifact(session, artifact_map, draft_report_obj)

            simulation = realization.simulation
            if (
                simulation is not None
                and simulation.ok
                and status in ACCEPTED_STATUSES
                and draft_result is not None
                and draft_row is not None
            ):
                sim_obj = self.artifacts.put_json(
                    session,
                    simulation.to_document(),
                    artifact_type="simulation",
                    schema_version=simulation.schema_version,
                    source_id=simulation.simulation_id,
                )
                version.simulation_object_hash = sim_obj.hash
                self._add_artifact(session, artifact_map, sim_obj)
                state_obj = self.artifacts.put_json(
                    session,
                    simulation.state.to_document(),
                    artifact_type="simulation_state",
                    schema_version=simulation.state.schema_version,
                    source_id=simulation.simulation_id,
                )
                version.simulation_state_object_hash = state_obj.hash
                self._add_artifact(session, artifact_map, state_obj)
                events_obj = self.artifacts.put_json(
                    session,
                    [event.to_document() for event in simulation.events],
                    artifact_type="simulation_events",
                    schema_version="1.0",
                    source_id=simulation.simulation_id,
                )
                version.simulation_events_object_hash = events_obj.hash
                self._add_artifact(session, artifact_map, events_obj)
                _, sim_report_obj, _ = register_validation_report(
                    session,
                    self.artifacts,
                    simulation.verification,
                    design_version_id=version_id,
                )
                version.validation_simulation_object_hash = sim_report_obj.hash
                self._add_artifact(session, artifact_map, sim_report_obj)
                options = (
                    simulation.options
                    if isinstance(simulation.options, SimulatorOptions)
                    else SimulatorOptions()
                )
                run_row = self.simulation_manager.register_completed_run(
                    session,
                    draft=draft_result.draft,
                    draft_record=draft_row,
                    result=simulation,
                    options=options,
                    design_version_id=version_id,
                    result_object_hash=sim_obj.hash,
                    result_object_uri=sim_obj.uri,
                )
                version.simulation_id = simulation.simulation_id
                version.simulation_hash = simulation.simulation_hash
                if run_row.snapshot_object_hash:
                    snap_artifact = session.get(ArtifactObject, run_row.snapshot_object_hash)
                    if snap_artifact is not None:
                        self._add_artifact(session, artifact_map, snap_artifact)

        if result.preview is not None:
            preview = result.preview
            preview_obj = self.artifacts.put_json(
                session,
                preview.to_document(),
                artifact_type="preview",
                schema_version=PREVIEW_SCHEMA_VERSION,
                source_id=preview.preview_id,
            )
            version.preview_object_hash = preview_obj.hash
            version.preview_id = preview.preview_id
            version.preview_hash = preview.content_hash()
            self._add_artifact(session, artifact_map, preview_obj)
            svg_text = render_preview_svg(preview)
            svg_obj = self.artifacts.put_text(
                session,
                svg_text,
                media_type=MEDIA_SVG,
                artifact_type="preview_svg",
                source_id=preview.preview_id,
            )
            version.preview_svg_object_hash = svg_obj.hash
            self._add_artifact(session, artifact_map, svg_obj)

        error_doc: dict[str, Any] | None = None
        if status == "failed":
            error_doc = self._build_failure_error(result, correlation_id=correlation_id)

        version.status = status
        version.ok = ok
        version.error_json = error_doc
        version.clarifications_json = clarifications
        version.unsupported_json = unsupported
        version.limitations_json = limitations
        version.history_json = history
        version.artifacts_json = list(artifact_map.values())
        design_request.status = status
        design_request.clarifications_json = clarifications
        design_request.unsupported_json = unsupported
        if is_auto_name(design.name, prompt, previous_derived):
            design.name = derived_design_name(spec_doc, prompt, status)
        design.updated_at = now
        session.flush()

        self.metrics.inc("design_requests_total")
        self.metrics.inc(f"design_requests_{status}")
        self._stage_metrics(status, result)

        response = self.build_design_run(session, version)
        if key:
            save_idempotency(
                session,
                scope,
                key,
                request_hash,
                200,
                response,
                resource_id=version_id,
            )
        return response

    # ------------------------------------------------------------------
    # Operations (optional async envelope; deterministic execution)
    # ------------------------------------------------------------------
    def operation_to_document(
        self, operation: OperationRecord, *, include_result: bool = True
    ) -> dict[str, Any]:
        document: dict[str, Any] = {
            "operation_id": operation.id,
            "id": operation.id,
            "kind": operation.kind,
            "status": operation.status,
            "stage": operation.stage,
            "progress": operation.progress,
            "result_ref": operation.result_ref,
            "error": operation.error_json,
            "correlation_id": operation.correlation_id,
            "created_at": iso_utc(operation.created_at),
            "updated_at": iso_utc(operation.updated_at),
            "links": {
                "self": f"/api/v1/operations/{operation.id}",
            },
        }
        if include_result and operation.result_json is not None:
            document["result"] = operation.result_json
        return document

    def submit_design_request_async(
        self,
        session: Session,
        design_id: str,
        prompt: str,
        *,
        idempotency_key: str | None = None,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        design = session.get(Design, design_id)
        if design is None:
            raise ApiError(
                404,
                "NOT_FOUND",
                "Design not found.",
                stage="design",
                details={"design_id": design_id},
            )
        now = utcnow()
        operation = OperationRecord(
            id=new_id("op"),
            kind="design_request",
            status="running",
            stage="nlp",
            progress=0,
            correlation_id=correlation_id,
            idempotency_key=idempotency_key,
            created_at=now,
            updated_at=now,
        )
        session.add(operation)
        session.flush()
        try:
            result = self.execute_design_request(
                session,
                design_id,
                prompt,
                idempotency_key=idempotency_key,
                correlation_id=correlation_id,
            )
        except ApiError as error:
            operation.status = "failed"
            operation.stage = error.stage
            operation.error_json = error.to_envelope(correlation_id or "unknown")["error"]
            operation.updated_at = utcnow()
            session.flush()
            raise
        except Exception as error:
            operation.status = "failed"
            operation.error_json = {
                "code": "INTERNAL_ERROR",
                "message": "Internal server error.",
                "stage": "internal",
                "details": {"error_type": type(error).__name__},
                "findings": [],
                "correlation_id": correlation_id,
            }
            operation.updated_at = utcnow()
            session.flush()
            raise
        operation.status = "completed"
        operation.stage = "completed"
        operation.progress = 100
        operation.result_ref = result["version_id"]
        operation.result_json = result
        operation.updated_at = utcnow()
        session.flush()
        return self.operation_to_document(operation, include_result=False)


__all__ = [
    "ACCEPTED_STATUSES",
    "Orchestrator",
    "guardrails_document",
]
