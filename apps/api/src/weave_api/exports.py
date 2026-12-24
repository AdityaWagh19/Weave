"""Exports: exact .weave, JSON/ZIP bundle with manifest, SVG/PNG/CSV rendering."""

from __future__ import annotations

import contextlib
import csv
import hashlib
import io
import json
import struct
import zipfile
import zlib
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from xml.sax.saxutils import escape

from sqlalchemy import select
from sqlalchemy.orm import Session
from weave_compiler import compile_source
from weave_domain.canonical import canonical_json
from weave_drafts import DraftArtifact
from weave_patterns import PatternArtifact
from weave_simulator import SimulationResult, simulate_draft
from weave_validation import ValidationReport

from weave_api.artifacts import (
    MEDIA_CSV,
    MEDIA_JSON,
    MEDIA_PNG,
    MEDIA_SVG,
    MEDIA_ZIP,
    ArtifactError,
    ArtifactObject,
    ArtifactService,
)
from weave_api.db.models import (
    Design,
    DesignRequest,
    DesignVersion,
    SimulationEventRecord,
)
from weave_api.domain_io import pattern_rows_to_ints
from weave_api.errors import ApiError
from weave_api.util import iso_utc, slugify

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


@dataclass(frozen=True, slots=True)
class ExportResult:
    media_type: str
    filename: str
    data: bytes
    format: str


def _matrix_rows(matrix: Any) -> list[list[int]]:
    if matrix is None:
        return []
    if isinstance(matrix, Sequence) and not isinstance(matrix, (str, bytes)):
        if not matrix:
            return []
        first = matrix[0]
        if isinstance(first, str):
            return pattern_rows_to_ints(list(matrix))
        if isinstance(first, Sequence):
            rows: list[list[int]] = []
            for row in matrix:
                rows.append([1 if int(cell) else 0 for cell in row])
            return rows
    raise ValueError("matrix must be a 2D array or row strings")


def render_matrix_svg(
    matrix: Any,
    *,
    cell_size: int = 12,
    artifact_hash: str | None = None,
    title: str = "WEAVE pattern matrix",
) -> str:
    rows = _matrix_rows(matrix)
    height_cells = len(rows)
    width_cells = len(rows[0]) if rows else 0
    width = max(1, width_cells * cell_size)
    height = max(1, height_cells * cell_size)
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'data-renderer="weave-vector-1"'
        + (f' data-artifact-hash="{escape(artifact_hash)}"' if artifact_hash else "")
        + ">",
        f"<title>{escape(title)}</title>",
        '<rect x="0" y="0" width="100%" height="100%" fill="#ffffff"/>',
    ]
    for y, row in enumerate(rows):
        for x, cell in enumerate(row):
            fill = "#111827" if cell else "#f8fafc"
            parts.append(
                f'<rect x="{x * cell_size}" y="{y * cell_size}" '
                f'width="{cell_size}" height="{cell_size}" fill="{fill}"/>'
            )
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def render_matrix_png(matrix: Any, *, cell_size: int | None = None) -> bytes:
    rows = _matrix_rows(matrix)
    height_cells = len(rows)
    width_cells = len(rows[0]) if rows else 0
    if height_cells < 1 or width_cells < 1:
        raise ValueError("matrix must not be empty")
    if cell_size is None:
        cell_size = max(1, min(12, 2048 // max(width_cells, height_cells)))
    if isinstance(cell_size, bool) or not isinstance(cell_size, int) or cell_size < 1:
        raise ValueError("cell_size must be a positive integer")
    width = width_cells * cell_size
    height = height_cells * cell_size
    if width > 8192 or height > 8192:
        raise ValueError("rendered PNG exceeds maximum dimensions")
    dark = bytes((17, 24, 39))
    light = bytes((248, 250, 252))
    raw = bytearray()
    for row in rows:
        scan = bytearray()
        scan.append(0)  # filter type 0 (None)
        for cell in row:
            scan.extend((dark if cell else light) * cell_size)
        line = bytes(scan)
        for _ in range(cell_size):
            raw.extend(line)
    compressed = zlib.compress(bytes(raw), level=9)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        PNG_SIGNATURE
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", compressed)
        + _png_chunk(b"IEND", b"")
    )


def png_dimensions(data: bytes) -> tuple[int, int]:
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("not a PNG file")
    if len(data) < 24 or data[12:16] != b"IHDR":
        raise ValueError("PNG missing IHDR")
    width, height = struct.unpack(">II", data[16:24])
    return int(width), int(height)


def render_matrix_csv(matrix: Any) -> str:
    rows = _matrix_rows(matrix)
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    for row in rows:
        writer.writerow([str(cell) for cell in row])
    return output.getvalue()


def _integrity_error(detail: str | None = None) -> ApiError:
    return ApiError(
        500,
        "EXPORT_INTEGRITY_ERROR",
        "Export artifact integrity check failed.",
        stage="export",
        details={"reason": detail} if detail else {},
    )


def load_version_artifacts(
    session: Session, artifacts: ArtifactService, version: DesignVersion
) -> dict[str, tuple[bytes, ArtifactObject]]:
    """Load and verify all linked artifacts for an accepted version."""
    hash_fields = {
        "design_spec": version.design_spec_object_hash,
        "dsl_source": version.dsl_object_hash,
        "ir": version.ir_object_hash,
        "pattern_base": version.pattern_base_object_hash,
        "pattern": version.pattern_object_hash,
        "validation_pattern": version.validation_pattern_object_hash,
        "validation_draft": version.validation_draft_object_hash,
        "validation_simulation": version.validation_simulation_object_hash,
        "draft": version.draft_object_hash,
        "simulation": version.simulation_object_hash,
        "simulation_state": version.simulation_state_object_hash,
        "simulation_events": version.simulation_events_object_hash,
        "preview": version.preview_object_hash,
        "preview_svg": version.preview_svg_object_hash,
    }
    loaded: dict[str, tuple[bytes, ArtifactObject]] = {}
    for key, digest in hash_fields.items():
        if not digest:
            continue
        try:
            data, obj = artifacts.get_bytes(session, digest)
        except ArtifactError as error:
            raise _integrity_error(key) from error
        loaded[key] = (data, obj)

    # Cross-check core artifact hashes where available (tamper/db mismatch).
    try:
        if "design_spec" in loaded:
            from weave_language import DesignSpec

            spec = DesignSpec.from_document(json.loads(loaded["design_spec"][0]))
            if version.design_spec_hash and spec.content_hash() != version.design_spec_hash:
                raise ValueError("design_spec hash mismatch")
        if "ir" in loaded:
            from weave_api.domain_io import ir_from_document

            ir = ir_from_document(json.loads(loaded["ir"][0]))
            if version.ir_hash and ir.content_hash() != version.ir_hash:
                raise ValueError("ir hash mismatch")
        if "pattern" in loaded:
            pattern = PatternArtifact.from_document(json.loads(loaded["pattern"][0]))
            if not pattern.verify() or pattern.artifact_hash() != version.pattern_hash:
                raise ValueError("pattern hash mismatch")
            if "pattern_base" in loaded:
                base = PatternArtifact.from_document(
                    json.loads(loaded["pattern_base"][0])
                )
                if not base.verify():
                    raise ValueError("base pattern verification failed")
        if "draft" in loaded:
            draft = DraftArtifact.from_document(json.loads(loaded["draft"][0]))
            if not draft.verify() or draft.artifact_hash() != version.draft_hash:
                raise ValueError("draft hash mismatch")
            if version.pattern_hash and draft.pattern_hash != version.pattern_hash:
                raise ValueError("draft/pattern linkage mismatch")
        for report_key in ("validation_pattern", "validation_draft", "validation_simulation"):
            if report_key in loaded:
                report = ValidationReport.from_document(json.loads(loaded[report_key][0]))
                if not report.verify():
                    raise ValueError("validation report verification failed")
        if "simulation" in loaded:
            simulation = SimulationResult.from_document(json.loads(loaded["simulation"][0]))
            if not simulation.verify():
                raise ValueError("simulation verification failed")
            if version.simulation_hash and simulation.simulation_hash != version.simulation_hash:
                raise ValueError("simulation hash mismatch")
            if version.draft_hash and simulation.draft_hash != version.draft_hash:
                raise ValueError("simulation/draft linkage mismatch")
    except ApiError:
        raise
    except Exception as error:
        raise _integrity_error(type(error).__name__) from error
    return loaded


def _simulation_summary(data: bytes) -> dict[str, Any]:
    document = json.loads(data)
    summary = {key: value for key, value in document.items() if key != "events"}
    summary["events_omitted"] = True
    return summary


def build_bundle(
    session: Session,
    artifacts: ArtifactService,
    version: DesignVersion,
    request: DesignRequest | None,
    design: Design,
    *,
    include_events: bool = False,
) -> tuple[bytes, dict[str, Any]]:
    loaded = load_version_artifacts(session, artifacts, version)
    entry_specs: dict[str, dict[str, Any]] = {}

    def add_entry(
        path: str,
        data: bytes,
        *,
        media_type: str,
        artifact_type: str,
        schema_version: str | None,
        source_id: str | None,
        core_hash: str | None = None,
    ) -> None:
        entry_specs[path] = {
            "data": data,
            "media_type": media_type,
            "artifact_type": artifact_type,
            "schema_version": schema_version,
            "source_id": source_id,
            "core_artifact_hash": core_hash,
        }

    core_hashes = {
        "design_spec": version.design_spec_hash,
        "ir": version.ir_hash,
        "pattern": version.pattern_hash,
        "draft": version.draft_hash,
        "simulation": version.simulation_hash,
    }

    if "dsl_source" in loaded:
        add_entry(
            "design.weave",
            loaded["dsl_source"][0],
            media_type="text/x-weave; charset=utf-8",
            artifact_type="dsl_source",
            schema_version="1.0",
            source_id=loaded["dsl_source"][1].source_id,
            core_hash=loaded["dsl_source"][1].hash,
        )
    mapping = [
        ("design_spec", "design_spec.json", "design_spec"),
        ("ir", "ir.json", "ir"),
        ("pattern_base", "pattern_base.json", "pattern_base"),
        ("pattern", "pattern.json", "pattern"),
        ("draft", "draft.json", "draft"),
        ("validation_pattern", "validation_pattern.json", "validation_report"),
        ("validation_draft", "validation_draft.json", "validation_report"),
        ("validation_simulation", "validation_simulation.json", "validation_report"),
        ("preview", "preview.json", "preview"),
        ("preview_svg", "preview.svg", "preview_svg"),
    ]
    for key, path, artifact_type in mapping:
        if key not in loaded:
            continue
        data, obj = loaded[key]
        # Skip duplicate base pattern if it has the same bytes as the lowered one.
        if key == "pattern_base" and "pattern" in loaded and loaded["pattern"][0] == data:
            continue
        schema_version = obj.schema_version
        if key in {"design_spec", "ir", "pattern_base", "pattern"}:
            with contextlib.suppress(Exception):
                schema_version = json.loads(data).get("schema_version", schema_version)
        schema_version = schema_version or "1.0"
        media_type = MEDIA_SVG if key == "preview_svg" else MEDIA_JSON
        add_entry(
            path,
            data,
            media_type=media_type,
            artifact_type=artifact_type,
            schema_version=schema_version,
            source_id=obj.source_id,
            core_hash=core_hashes.get(key) or obj.hash,
        )
    if "simulation" in loaded:
        sim_data = loaded["simulation"][0]
        summary = _simulation_summary(sim_data)
        summary_bytes = canonical_json(summary).encode("utf-8")
        sim_obj = loaded["simulation"][1]
        add_entry(
            "simulation_summary.json",
            summary_bytes,
            media_type=MEDIA_JSON,
            artifact_type="simulation_summary",
            schema_version=sim_obj.schema_version or "1.0",
            source_id=sim_obj.source_id or version.simulation_id,
            core_hash=version.simulation_hash,
        )
    events_included = False
    if include_events and version.simulation_id:
        rows = session.scalars(
            select(SimulationEventRecord)
            .where(SimulationEventRecord.simulation_id == version.simulation_id)
            .order_by(SimulationEventRecord.sequence_number)
        ).all()
        events_docs = [
            {
                "simulation_id": row.simulation_id,
                "sequence_number": row.sequence_number,
                "event_type": row.event_type,
                "pick_index": row.pick_index,
                "phase": row.phase,
                "payload": row.payload_json,
                "operation": row.operation,
                "snapshot_ref": row.snapshot_ref,
                "event_id": row.event_id,
                "timestamp": iso_utc(row.created_at),
            }
            for row in rows
        ]
        events_bytes = canonical_json(events_docs).encode("utf-8")
        add_entry(
            "events.json",
            events_bytes,
            media_type=MEDIA_JSON,
            artifact_type="simulation_events",
            schema_version="1.0",
            source_id=version.simulation_id,
        )
        events_included = True

    entries: list[dict[str, Any]] = []
    manifest_entries: list[dict[str, Any]] = []
    for path in sorted(entry_specs):
        spec = entry_specs[path]
        data = spec["data"]
        digest = hashlib.sha256(data).hexdigest()
        entries.append(path)
        manifest_entries.append(
            {
                "path": path,
                "media_type": spec["media_type"],
                "artifact_type": spec["artifact_type"],
                "schema_version": spec["schema_version"],
                "artifact_version": spec["schema_version"],
                "sha256": digest,
                "size_bytes": len(data),
                "source_id": spec["source_id"] or version.id,
                "core_artifact_hash": spec["core_artifact_hash"],
            }
        )
    manifest = {
        "manifest_version": "1.0",
        "export_schema_version": "1.0",
        "format": "weave-json-bundle",
        "design_id": design.id,
        "design_name": design.name,
        "version_id": version.id,
        "version_number": version.version_number,
        "status": version.status,
        "ok": bool(version.ok),
        "exported_at": iso_utc(version.created_at),
        "source_ids": {
            "design_id": design.id,
            "version_id": version.id,
            "request_id": version.request_id,
            "design_spec_hash": version.design_spec_hash,
            "ir_hash": version.ir_hash,
            "pattern_id": version.pattern_id,
            "pattern_hash": version.pattern_hash,
            "draft_id": version.draft_id,
            "draft_hash": version.draft_hash,
            "simulation_id": version.simulation_id,
            "simulation_hash": version.simulation_hash,
            "preview_id": version.preview_id,
        },
        "entries": manifest_entries,
        "omitted": {
            "prompt": "Full user prompt is omitted by default.",
            "events": (
                "Included because include_events=true."
                if events_included
                else "Excluded by default (include_events=false)."
            ),
            "secrets": "No secrets/credentials are present in exports.",
        },
        "prompt_included": False,
        "secrets_included": False,
        "hash_verification": "sha256",
    }
    manifest_bytes = canonical_json(manifest).encode("utf-8")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        fixed_date = (1980, 1, 1, 0, 0, 0)

        def _write(name: str, data: bytes) -> None:
            info = zipfile.ZipInfo(filename=name, date_time=fixed_date)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, data)

        _write("manifest.json", manifest_bytes)
        for path in sorted(entries):
            _write(path, entry_specs[path]["data"])
    return buffer.getvalue(), manifest


def verify_bundle_zip(data: bytes) -> dict[str, Any]:
    """Verify bundle manifest entries (SHA-256/size/presence)."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data), "r")
    except zipfile.BadZipFile as error:
        raise ValueError("not a valid ZIP bundle") from error
    with archive:
        names = set(archive.namelist())
        if "manifest.json" not in names:
            raise ValueError("bundle missing manifest.json")
        manifest = json.loads(archive.read("manifest.json"))
        entries: dict[str, bytes] = {}
        for entry in manifest.get("entries", []):
            path = entry.get("path")
            if not isinstance(path, str) or path not in names:
                raise ValueError(f"bundle entry missing: {path}")
            content = archive.read(path)
            digest = hashlib.sha256(content).hexdigest()
            if digest != entry.get("sha256"):
                raise ValueError(f"bundle entry hash mismatch: {path}")
            if len(content) != entry.get("size_bytes"):
                raise ValueError(f"bundle entry size mismatch: {path}")
            entries[path] = content
        listed = {entry.get("path") for entry in manifest.get("entries", [])}
        extra = names - listed - {"manifest.json"}
        if extra:
            raise ValueError("bundle contains unlisted entries")
        return {
            "manifest": manifest,
            "entries": entries,
            "manifest_bytes": archive.read("manifest.json"),
        }


def reproduce_from_bundle(data: bytes) -> dict[str, Any]:
    """Verify bundle hashes and deterministically recompile/re-simulate it."""
    verified = verify_bundle_zip(data)
    entries = verified["entries"]
    manifest = verified["manifest"]
    result: dict[str, Any] = {"manifest": manifest, "verified": True}
    if "design.weave" in entries:
        source = entries["design.weave"].decode("utf-8")
        compiled = compile_source(source)
        if not compiled.ok or compiled.ir is None:
            raise ValueError("bundle DSL failed to compile")
        result["ir_hash"] = compiled.ir.content_hash()
        manifest_ir_hash = manifest["source_ids"].get("ir_hash")
        if manifest_ir_hash and compiled.ir.content_hash() != manifest_ir_hash:
            raise ValueError("recompiled IR hash does not match bundle manifest")
        if "pattern.json" in entries:
            pattern = PatternArtifact.from_document(json.loads(entries["pattern.json"]))
            if not pattern.verify():
                raise ValueError("bundle pattern failed verification")
            result["pattern_hash"] = pattern.artifact_hash()
        if "draft.json" in entries:
            draft = DraftArtifact.from_document(json.loads(entries["draft.json"]))
            if not draft.verify():
                raise ValueError("bundle draft failed verification")
            simulation = simulate_draft(draft)
            result["simulation_hash"] = simulation.simulation_hash
            result["final_matrix_hash"] = simulation.final_matrix_hash
            result["simulation_ok"] = simulation.ok
            manifest_sim_hash = manifest["source_ids"].get("simulation_hash")
            if manifest_sim_hash and simulation.simulation_hash != manifest_sim_hash:
                raise ValueError("re-simulated hash does not match bundle manifest")
    return result


def export_version(
    session: Session,
    artifacts: ArtifactService,
    *,
    design: Design,
    version: DesignVersion,
    request: DesignRequest | None,
    fmt: str,
    include_events: bool = False,
) -> ExportResult:
    normalized = (fmt or "").strip().lower()
    if normalized not in {"weave", "json", "zip", "bundle", "svg", "png", "csv", "pdf"}:
        raise ApiError(
            422,
            "EXPORT_FORMAT_INVALID",
            "Unsupported export format.",
            stage="export",
            details={
                "format": fmt,
                "supported": [
                    "weave",
                    "json",
                    "zip",
                    "bundle",
                    "svg",
                    "png",
                    "csv",
                ],
            },
        )
    if version.status not in {"ok", "limited"}:
        raise ApiError(
            422,
            "EXPORT_VERSION_NOT_ACCEPTED",
            "Only accepted (ok/limited) design versions can be exported.",
            stage="export",
            details={"version_id": version.id, "status": version.status},
        )
    if normalized == "pdf":
        raise ApiError(
            422,
            "EXPORT_FORMAT_UNSUPPORTED",
            "PDF export is deferred (Should requirement) and not available in R1.",
            stage="export",
            details={"format": "pdf", "note": "Use json/zip bundle or weave/svg/png/csv."},
        )
    stem = f"{slugify(design.name)}-v{version.version_number}"
    if normalized in {"json", "zip", "bundle"}:
        bundle, _manifest = build_bundle(
            session,
            artifacts,
            version,
            request,
            design,
            include_events=include_events,
        )
        return ExportResult(MEDIA_ZIP, f"{stem}.weave.zip", bundle, "bundle")
    loaded = load_version_artifacts(session, artifacts, version)
    if normalized == "weave":
        if "dsl_source" not in loaded:
            raise ApiError(
                422,
                "EXPORT_NO_DSL",
                "Selected version has no stored DSL source.",
                stage="export",
            )
        return ExportResult(
            "text/x-weave; charset=utf-8",
            f"{stem}.weave",
            loaded["dsl_source"][0],
            "weave",
        )
    if "pattern" not in loaded:
        raise ApiError(
            422,
            "EXPORT_NO_PATTERN",
            "Selected version has no pattern artifact to render.",
            stage="export",
        )
    pattern_doc = json.loads(loaded["pattern"][0])
    matrix = _matrix_rows(pattern_doc.get("matrix"))
    if normalized == "svg":
        text = render_matrix_svg(
            matrix, artifact_hash=version.pattern_hash, title=f"{design.name} pattern matrix"
        )
        return ExportResult(MEDIA_SVG, f"{stem}.svg", text.encode("utf-8"), "svg")
    if normalized == "png":
        try:
            png = render_matrix_png(matrix)
        except ValueError as error:
            raise ApiError(
                422,
                "EXPORT_RENDER_FAILED",
                f"PNG rendering failed: {error}",
                stage="export",
            ) from error
        return ExportResult(MEDIA_PNG, f"{stem}.png", png, "png")
    if normalized == "csv":
        text = render_matrix_csv(matrix)
        return ExportResult(MEDIA_CSV, f"{stem}.csv", text.encode("utf-8"), "csv")
    raise ApiError(
        422,
        "EXPORT_FORMAT_INVALID",
        "Unsupported export format.",
        stage="export",
    )


__all__ = [
    "PNG_SIGNATURE",
    "ExportResult",
    "build_bundle",
    "export_version",
    "load_version_artifacts",
    "png_dimensions",
    "render_matrix_csv",
    "render_matrix_png",
    "render_matrix_svg",
    "reproduce_from_bundle",
    "verify_bundle_zip",
]
