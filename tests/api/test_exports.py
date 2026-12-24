"""Export formats, manifest verification and deterministic round-trip tests."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import zipfile
import zlib

from fastapi.testclient import TestClient
from weave_api.exports import (
    PNG_SIGNATURE,
    reproduce_from_bundle,
    verify_bundle_zip,
)

from tests.api.conftest import (
    CLARIFY_PROMPT,
    DEMO_PROMPT,
    SMALL_DEMO_PROMPT,
    create_design,
    create_design_with_run,
    submit_prompt,
)


def test_weave_export_exact_dsl(client: TestClient) -> None:
    design_id, run = create_design_with_run(client)
    response = client.get(f"/api/v1/designs/{design_id}/export?format=weave")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/x-weave")
    assert "attachment" in response.headers["content-disposition"]
    assert ".weave" in response.headers["content-disposition"]
    assert response.content.decode("utf-8") == run["dsl_source"]
    assert response.headers["x-weave-version-id"] == run["version_id"]
    assert response.headers["x-request-id"].startswith("req_")


def test_bundle_zip_manifest_hashes_roundtrip_and_no_prompt(client: TestClient) -> None:
    design_id, run = create_design_with_run(client, SMALL_DEMO_PROMPT)
    for fmt in ("zip", "json", "bundle"):
        response = client.get(f"/api/v1/designs/{design_id}/export?format={fmt}")
        assert response.status_code == 200, response.text
        assert response.headers["content-type"].startswith("application/zip")
        data = response.content
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = set(archive.namelist())
            assert "manifest.json" in names
            manifest = json.loads(archive.read("manifest.json"))
            # Required canonical artifacts present.
            assert {
                "design.weave",
                "design_spec.json",
                "ir.json",
                "pattern.json",
                "draft.json",
                "validation_pattern.json",
                "validation_draft.json",
                "validation_simulation.json",
                "simulation_summary.json",
                "preview.json",
                "preview.svg",
            } <= names
            assert "events.json" not in names
            assert manifest["prompt_included"] is False
            assert manifest["secrets_included"] is False
            assert manifest["source_ids"]["design_id"] == design_id
            assert manifest["source_ids"]["version_id"] == run["version_id"]
            assert manifest["source_ids"]["simulation_hash"] == run["simulation"]["simulation_hash"]
            assert "prompt" in manifest["omitted"]
            assert "events" in manifest["omitted"]
            listed_paths = set()
            for entry in manifest["entries"]:
                path = entry["path"]
                listed_paths.add(path)
                assert path in names
                content = archive.read(path)
                assert hashlib.sha256(content).hexdigest() == entry["sha256"]
                assert len(content) == entry["size_bytes"]
                assert entry["media_type"]
                assert entry["source_id"]
                assert entry.get("schema_version") is not None or path.endswith("preview_svg")
            assert names - listed_paths == {"manifest.json"}
            # Simulation summary omits raw event log.
            sim_summary = json.loads(archive.read("simulation_summary.json"))
            assert "events" not in sim_summary
            assert sim_summary["events_omitted"] is True
            # No full prompt anywhere in the bundle by default.
            prompt_marker = SMALL_DEMO_PROMPT[:28]
            for name in names:
                assert prompt_marker.encode() not in archive.read(name), name
        verified = verify_bundle_zip(data)
        assert verified["manifest"] == manifest
        roundtrip = reproduce_from_bundle(data)
        assert roundtrip["simulation_hash"] == run["simulation"]["simulation_hash"]
        assert roundtrip["final_matrix_hash"] == run["simulation"]["final_matrix_hash"]
        assert roundtrip["simulation_ok"] is True


def test_include_events_option_and_hash_tamper_on_bundle(client: TestClient) -> None:
    design_id, run = create_design_with_run(client)
    response = client.get(
        f"/api/v1/designs/{design_id}/export?format=zip&include_events=true"
    )
    assert response.status_code == 200
    verified = verify_bundle_zip(response.content)
    assert "events.json" in verified["entries"]
    events = json.loads(verified["entries"]["events.json"])
    assert len(events) == len(run["simulation"]["events"])
    assert [e["sequence_number"] for e in events] == [
        e["sequence_number"] for e in run["simulation"]["events"]
    ]
    assert "include_events=true" in verified["manifest"]["omitted"]["events"]

    # Modify the manifest hash or entry to prove verify_bundle_zip detects tamper.
    source = zipfile.ZipFile(io.BytesIO(response.content))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as tampered:
        for info in source.infolist():
            data = source.read(info.filename)
            if info.filename == "pattern.json":
                data = data.replace(b'"pattern"', b'"tamperd"', 1)
            tampered.writestr(info, data)
    source.close()
    try:
        verify_bundle_zip(buffer.getvalue())
    except ValueError as error:
        assert "hash mismatch" in str(error)
    else:  # pragma: no cover
        raise AssertionError("tampered bundle should fail verification")


def test_svg_png_csv_exports(client: TestClient) -> None:
    design_id, run = create_design_with_run(client, SMALL_DEMO_PROMPT)
    svg_response = client.get(f"/api/v1/designs/{design_id}/export?format=svg")
    assert svg_response.status_code == 200
    assert svg_response.headers["content-type"].startswith("image/svg+xml")
    svg = svg_response.text
    assert svg.lstrip().startswith("<?xml") or svg.lstrip().startswith("<svg")
    assert "<svg" in svg and "<rect" in svg
    assert "<image" not in svg
    assert "data-renderer=\"weave-vector-1\"" in svg
    import xml.etree.ElementTree as ET

    parsed = ET.fromstring(svg)
    assert parsed.tag.endswith("svg")

    png_response = client.get(f"/api/v1/designs/{design_id}/export?format=png")
    assert png_response.status_code == 200
    assert png_response.headers["content-type"].startswith("image/png")
    png = png_response.content
    assert png.startswith(PNG_SIGNATURE)
    width, height = __import__("struct").unpack(">II", png[16:24])
    assert width > 0 and height > 0
    # Verify IDAT decompresses to expected scanline size: height*(1+width*3).
    idat_start = png.find(b"IDAT")
    assert idat_start > 0
    length = int.from_bytes(png[idat_start - 4 : idat_start], "big")
    compressed = png[idat_start + 4 : idat_start + 4 + length]
    raw = zlib.decompress(compressed)
    assert len(raw) == height * (1 + width * 3)
    assert png.endswith(b"IEND\xaeB`\x82")

    csv_response = client.get(f"/api/v1/designs/{design_id}/export?format=csv")
    assert csv_response.status_code == 200
    assert csv_response.headers["content-type"].startswith("text/csv")
    rows = list(csv.reader(io.StringIO(csv_response.text)))
    expected = [[str(cell) for cell in row] for row in run["pattern"]["matrix"]]
    assert rows == expected


def test_export_selected_version_and_pdf_deferred(client: TestClient) -> None:
    design_id = create_design(client)
    first = submit_prompt(client, design_id, DEMO_PROMPT)
    second = submit_prompt(client, design_id, SMALL_DEMO_PROMPT)
    assert first["version_id"] != second["version_id"]

    # Default export uses latest accepted version (second).
    default = client.get(f"/api/v1/designs/{design_id}/export?format=weave")
    assert default.status_code == 200
    assert default.content.decode("utf-8") == second["dsl_source"]
    assert default.headers["x-weave-version-id"] == second["version_id"]

    # Explicit older accepted version exports the older exact DSL/artifacts.
    older = client.get(
        f"/api/v1/designs/{design_id}/export?format=weave&version_id={first['version_id']}"
    )
    assert older.status_code == 200
    assert older.content.decode("utf-8") == first["dsl_source"]
    assert older.headers["x-weave-version-id"] == first["version_id"]
    older_bundle = client.get(
        f"/api/v1/designs/{design_id}/export?format=zip&version_id={first['version_id']}"
    )
    assert older_bundle.status_code == 200
    manifest = verify_bundle_zip(older_bundle.content)["manifest"]
    assert manifest["version_id"] == first["version_id"]
    assert manifest["source_ids"]["pattern_hash"] == first["pattern"]["artifact_hash"]

    pdf = client.get(f"/api/v1/designs/{design_id}/export?format=pdf")
    assert pdf.status_code == 422
    error = pdf.json()["error"]
    assert error["code"] == "EXPORT_FORMAT_UNSUPPORTED"
    assert error["stage"] == "export"

    unknown = client.get(f"/api/v1/designs/{design_id}/export?format=docx")
    assert unknown.status_code == 422
    assert unknown.json()["error"]["code"] == "EXPORT_FORMAT_INVALID"

    # Unknown version / design.
    missing_version = client.get(
        f"/api/v1/designs/{design_id}/export?format=zip&version_id=ver_missing"
    )
    assert missing_version.status_code == 404
    missing_design = client.get("/api/v1/designs/dsg_missing/export?format=zip")
    assert missing_design.status_code == 404


def test_export_integrity_failure_on_tamper(client: TestClient, settings) -> None:
    design_id, run = create_design_with_run(client)
    draft_artifact = next(
        artifact for artifact in run["artifacts"] if artifact["artifact_type"] == "draft"
    )
    from weave_api.artifacts import FilesystemArtifactStore

    store = FilesystemArtifactStore(settings.artifact_root)
    store._path(draft_artifact["hash"]).write_bytes(b"corrupt draft")
    response = client.get(f"/api/v1/designs/{design_id}/export?format=zip")
    assert response.status_code == 500
    error = response.json()["error"]
    assert error["code"] == "EXPORT_INTEGRITY_ERROR"
    assert error["stage"] == "export"
    weave_response = client.get(f"/api/v1/designs/{design_id}/export?format=weave")
    assert weave_response.status_code == 500
    assert weave_response.json()["error"]["code"] == "EXPORT_INTEGRITY_ERROR"


def test_export_design_without_accepted_version_rejected(client: TestClient) -> None:
    design_id = create_design(client)
    submit_prompt(client, design_id, CLARIFY_PROMPT)
    response = client.get(f"/api/v1/designs/{design_id}/export?format=zip")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "EXPORT_NO_ACCEPTED_VERSION"
