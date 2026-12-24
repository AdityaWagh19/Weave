"""Reproducible WEAVE R1 demo script (P9).

Runs the deterministic R1 vertical slice through the FastAPI app with a
temporary SQLite database and filesystem artifact store (no network, no
secrets, no server required). Exercises the verified natural-language prompts
from the deterministic baseline, an unsupported weave, an ambiguous request,
artifact inspection, simulation stepping, export and reload/reproduction.

Usage::

    .venv\\Scripts\\python.exe scripts/demo.py [--work-dir <dir>] [--output <json>]

Expected statuses are asserted; exit code 0 means the demo completed cleanly.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
for _relative in (
    "packages/domain/src",
    "packages/dsl/src",
    "packages/compiler/src",
    "packages/patterns/src",
    "packages/validation/src",
    "packages/drafts/src",
    "packages/simulator/src",
    "packages/language/src",
    "packages/design/src",
    "apps/api/src",
):
    _path = str(ROOT / _relative)
    if _path not in sys.path:
        sys.path.insert(0, _path)

from fastapi.testclient import TestClient  # noqa: E402
from weave_api.config import Settings  # noqa: E402
from weave_api.exports import reproduce_from_bundle, verify_bundle_zip  # noqa: E402
from weave_api.main import create_app  # noqa: E402

DEMO_CASES: tuple[dict[str, str], ...] = (
    {
        "label": "scarf (2/2 twill, float limit)",
        "prompt": (
            "A navy 2/2 twill scarf with a 4x4 repeat, 20 cm wide and 160 cm long, "
            "and a four-pick float limit."
        ),
        "expected": "ok",
    },
    {
        "label": "throw (2/2 twill)",
        "prompt": "A wool throw in 2/2 twill, 8x8 repeat, 140 cm wide and 200 cm long.",
        "expected": "ok",
    },
    {
        "label": "apron (plain weave)",
        "prompt": "A linen apron in plain weave, 8x8 repeat, 60 cm wide and 80 cm long.",
        "expected": "ok",
    },
    {
        "label": "cushion (8-end satin)",
        "prompt": "A cotton cushion in 8-end satin, 8x8 repeat, 45 cm wide and 45 cm long.",
        "expected": "ok",
    },
    {
        "label": "placemat (2/2 basket)",
        "prompt": "A placemat in 2/2 basket weave, 4x4 repeat, 30 cm wide and 45 cm long.",
        "expected": "ok",
    },
    {
        "label": "creative scarf (stripes motif + fringe)",
        "prompt": (
            "A 2/2 twill scarf, 4x4 repeat, 20 cm wide and 160 cm long, with a "
            "horizontal stripes motif and fringe finish."
        ),
        "expected": "ok",
    },
    {
        "label": "unsupported (waffle)",
        "prompt": "Waffle weave.",
        "expected": "unsupported",
    },
    {
        "label": "ambiguous (missing twill variant)",
        "prompt": "A twill.",
        "expected": "clarify",
    },
)


def run_demo(work_dir: Path) -> dict[str, Any]:
    work_dir.mkdir(parents=True, exist_ok=True)
    settings = Settings(
        database_url=f"sqlite:///{(work_dir / 'demo.db').as_posix()}",
        artifact_root=work_dir / "artifacts",
        environment="demo",
        log_level="ERROR",
        log_json=False,
        rate_limit_enabled=False,
    )
    app = create_app(settings)
    results: list[dict[str, Any]] = []
    with TestClient(app) as client:
        if client.get("/api/v1/ready").status_code != 200:
            raise RuntimeError("API readiness check failed")
        first_ok: dict[str, Any] | None = None
        for case in DEMO_CASES:
            created = client.post("/api/v1/designs", json={"name": case["label"]})
            if created.status_code != 201:
                raise RuntimeError(f"create design failed: {created.text}")
            design_id = created.json()["design_id"]
            response = client.post(
                f"/api/v1/designs/{design_id}/requests",
                json={"prompt": case["prompt"]},
            )
            if response.status_code != 200:
                raise RuntimeError(f"request failed for {case['label']}: {response.text}")
            run = response.json()
            if run["status"] != case["expected"]:
                raise RuntimeError(
                    f"{case['label']}: expected {case['expected']}, got {run['status']}"
                )
            result = {
                "label": case["label"],
                "prompt": case["prompt"],
                "status": run["status"],
                "ok": run["ok"],
                "design_id": design_id,
                "version_id": run["version_id"],
                "ir_hash": run.get("ir_hash"),
                "pattern_hash": (run.get("pattern") or {}).get("artifact_hash"),
                "draft_hash": (run.get("draft") or {}).get("draft_hash"),
                "simulation_hash": (run.get("simulation") or {}).get("simulation_hash"),
                "final_matrix_hash": (run.get("simulation") or {}).get("final_matrix_hash"),
                "artifact_count": len(run.get("artifacts") or []),
                "clarifications": [
                    {"field": item.get("field"), "question": item.get("question")}
                    for item in run.get("clarifications") or []
                ],
                "unsupported": [item.get("item") for item in run.get("unsupported") or []],
            }
            results.append(result)
            if run["status"] == "ok" and first_ok is None:
                first_ok = {**run, "_design_id": design_id}

        if first_ok is None:
            raise RuntimeError("no accepted design in demo")
        design_id = first_ok["_design_id"]
        run = first_ok

        # Inspect recorded artifacts: every hash downloads and verifies.
        for artifact in run["artifacts"]:
            download = client.get(f"/api/v1/artifacts/{artifact['hash']}")
            if download.status_code != 200:
                raise RuntimeError(f"artifact download failed: {artifact['hash']}")
            if hashlib.sha256(download.content).hexdigest() != artifact["hash"]:
                raise RuntimeError(f"artifact hash mismatch: {artifact['hash']}")

        # Step a persisted simulation session: create, step once, run to completion.
        created_sim = client.post("/api/v1/simulations", json={"draft": run["draft"]})
        if created_sim.status_code != 201:
            raise RuntimeError(f"simulation create failed: {created_sim.text}")
        sim_id = created_sim.json()["simulation_id"]
        step = client.post(
            f"/api/v1/simulations/{sim_id}/commands", json={"command": "step"}
        )
        if step.status_code != 200:
            raise RuntimeError(f"simulation step failed: {step.text}")
        completed = client.post(
            f"/api/v1/simulations/{sim_id}/commands", json={"command": "run"}
        )
        if completed.status_code != 200 or completed.json()["status"] != "completed":
            raise RuntimeError(f"simulation run failed: {completed.text}")
        events = client.get(f"/api/v1/simulations/{sim_id}/events?limit=20").json()

        # Exports: .weave, ZIP/JSON bundle, SVG, PNG, CSV; PDF is deferred (Should).
        exports: dict[str, Any] = {}
        for fmt in ("weave", "zip", "svg", "png", "csv"):
            response = client.get(f"/api/v1/designs/{design_id}/export?format={fmt}")
            if response.status_code != 200:
                raise RuntimeError(f"export {fmt} failed: {response.text}")
            exports[fmt] = {
                "status": response.status_code,
                "content_type": response.headers.get("content-type"),
                "size_bytes": len(response.content),
                "sha256": hashlib.sha256(response.content).hexdigest(),
            }
        bundle_response = client.get(f"/api/v1/designs/{design_id}/export?format=zip")
        verified = verify_bundle_zip(bundle_response.content)
        roundtrip = reproduce_from_bundle(bundle_response.content)
        pdf = client.get(f"/api/v1/designs/{design_id}/export?format=pdf")
        if pdf.status_code != 422:
            raise RuntimeError(f"PDF should be deferred with 422, got {pdf.status_code}")
        exports["pdf"] = {
            "status": pdf.status_code,
            "code": pdf.json()["error"]["code"],
            "note": "deferred Should item",
        }

        # Reload the accepted design and confirm identical logical hashes.
        reloaded = client.get(f"/api/v1/designs/{design_id}").json()["latest_run"]
        if reloaded["simulation"]["simulation_hash"] != run["simulation"]["simulation_hash"]:
            raise RuntimeError("reloaded simulation hash mismatch")

        return {
            "schema": "weave-demo-v1",
            "ok": True,
            "prompts": results,
            "workload": {
                "design_id": design_id,
                "version_id": run["version_id"],
                "simulation_id": sim_id,
                "simulation_status": completed.json()["status"],
                "simulation_matches": completed.json()["matches"],
                "event_count": completed.json()["event_count"],
                "events_sample_count": len(events["events"]),
                "pipeline_simulation_hash": run["simulation"]["simulation_hash"],
                "manual_simulation_hash": completed.json()["simulation_hash"],
            },
            "exports": exports,
            "bundle_manifest": {
                "entries": len(verified["entries"]),
                "prompt_included": verified["manifest"]["prompt_included"],
                "secrets_included": verified["manifest"]["secrets_included"],
                "roundtrip_simulation_hash": roundtrip["simulation_hash"],
            },
            "reload": {
                "version_id": reloaded["version_id"],
                "simulation_hash_match": True,
                "artifact_count": len(reloaded["artifacts"]),
            },
            "design_ids": {item["label"]: item["design_id"] for item in results},
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="WEAVE R1 reproducible demo")
    parser.add_argument("--work-dir", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args(argv)
    try:
        if args.work_dir is None:
            with tempfile.TemporaryDirectory(prefix="weave-demo-") as temp_dir:
                report = run_demo(Path(temp_dir))
        else:
            report = run_demo(args.work_dir)
    except Exception as error:  # pragma: no cover - CLI error surface
        print(json.dumps({"ok": False, "error": f"{type(error).__name__}: {error}"}, indent=2))
        return 1
    text = json.dumps(report, indent=2, sort_keys=True)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
