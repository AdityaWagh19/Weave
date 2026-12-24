"""Reproducible WEAVE P9 benchmark suite (NFR-PERF-01..05 + API/DB smoke).

Run from the repository root with the project interpreter::

    .venv\\Scripts\\python.exe scripts/benchmark.py

Every workload is warmed up and timed repeatedly; the report records median and
p95 (nearest-rank) in milliseconds. Targets are the frozen NFRs from
docs/requirements.md. Frontend performance (NFR-PERF-06/07) requires P7 and is
reported as not measured here. No network access or external services are used;
the API smoke uses FastAPI's TestClient with a temporary SQLite database and
filesystem artifact store.
"""

from __future__ import annotations

import argparse
import ctypes
import importlib.metadata
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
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
from weave_compiler import compile_source  # noqa: E402
from weave_domain import Boundary, Repeat  # noqa: E402
from weave_drafts import generate_draft  # noqa: E402
from weave_dsl import validate_source  # noqa: E402
from weave_patterns import generate_pattern, resolve_generator  # noqa: E402
from weave_simulator import SimulationSession, SimulationStatus, SimulatorOptions  # noqa: E402
from weave_validation import (  # noqa: E402
    SymmetryMode,
    ValidationConstraints,
    ValidationOptions,
    validate_pattern,
)

PACKAGES = (
    "lark",
    "pydantic",
    "fastapi",
    "starlette",
    "uvicorn",
    "sqlalchemy",
    "alembic",
    "psycopg",
    "httpx",
    "numpy",
    "hypothesis",
    "pytest",
    "ruff",
    "mypy",
    "weave-api",
)

TWILL_64_DSL = '''weave "benchmark-twill-64" version "1.0" {
  yarn warp {
    material: cotton
    colours: [navy, white]
    density: 24 ends_per_cm
  }
  yarn weft {
    material: cotton
    colours: [white]
    density: 22 picks_per_cm
  }
  structure twill {
    variant: "2/2"
    repeat: 4x4
    dimensions: 64x64
    warp_over: 2
    weft_over: 2
    step: 1
  }
}'''

DIAMOND_64_DSL = '''weave "benchmark-diamond-64" version "1.0" {
  yarn warp {
    material: wool
    colours: [grey]
    density: 18 ends_per_cm
  }
  yarn weft {
    material: wool
    colours: [grey]
    density: 16 picks_per_cm
  }
  structure diamond {
    base: twill
    variant: "2/2"
    repeat: 8x8
    dimensions: 64x64
  }
}'''

SMALL_PIPELINE_PROMPT = (
    "A linen apron in plain weave, 8x8 repeat, 60 cm wide and 80 cm long."
)


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(fraction * len(ordered)) - 1))
    return ordered[index]


def _run_command(command: list[str], timeout: float = 5.0) -> str | None:
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    output = (completed.stdout or "").strip()
    return output or None


def _cpu_name() -> str:
    if platform.system() == "Windows":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            ) as key:
                value, _ = winreg.QueryValueEx(key, "ProcessorNameString")
                if isinstance(value, str) and value.strip():
                    return value.strip()
        except OSError:
            pass
    return platform.processor() or "unknown"


def _total_ram_gib() -> float | None:
    try:
        if platform.system() == "Windows":
            class MemoryStatusEx(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = MemoryStatusEx()
            status.dwLength = ctypes.sizeof(MemoryStatusEx)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):  # type: ignore[attr-defined]
                return round(status.ullTotalPhys / (1024**3), 2)
        else:
            page_size = os.sysconf("SC_PAGE_SIZE")
            pages = os.sysconf("SC_PHYS_PAGES")
            return round((page_size * pages) / (1024**3), 2)
    except (AttributeError, OSError, ValueError):
        return None
    return None


def _environment() -> dict[str, Any]:
    packages: dict[str, str | None] = {}
    for name in PACKAGES:
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    gpu = _run_command(
        [
            "nvidia-smi",
            "--query-gpu=name,driver_version,memory.total",
            "--format=csv,noheader",
        ]
    )
    node = _run_command(["node", "--version"])
    pnpm = _run_command(["pnpm", "--version"])
    commit = _run_command(["git", "rev-parse", "HEAD"])
    return {
        "os": platform.platform(),
        "os_release": platform.release(),
        "machine": platform.machine(),
        "processor": _cpu_name(),
        "logical_cpus": os.cpu_count(),
        "ram_gib": _total_ram_gib(),
        "python": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "python_executable": sys.executable,
        "packages": packages,
        "gpu_nvidia_smi": gpu,
        "node": node,
        "pnpm": pnpm,
        "git_commit": commit,
        "browser": None,
        "frontend_perf": "not measured (P7 pending)",
    }


def _benchmark(
    name: str,
    fn: Callable[[], Any],
    *,
    samples: int,
    warmup: int = 2,
) -> tuple[dict[str, Any], Any]:
    result: Any = None
    for _ in range(warmup):
        result = fn()
    timings: list[float] = []
    for _ in range(samples):
        started = time.perf_counter()
        result = fn()
        timings.append((time.perf_counter() - started) * 1000.0)
    summary = {
        "name": name,
        "samples": samples,
        "median_ms": round(statistics.median(timings), 2),
        "p95_ms": round(_percentile(timings, 0.95), 2),
        "min_ms": round(min(timings), 2),
        "max_ms": round(max(timings), 2),
    }
    return summary, result


def _large_dsl(target_bytes: int = 9800) -> str:
    template = '''weave "benchmark-10kb" version "1.0" {
  yarn warp {
    material: cotton
    colours: [navy, white]
    density: 24 ends_per_cm
  }
  yarn weft {
    material: cotton
    colours: [white]
    density: 22 picks_per_cm
  }
  structure twill {
    variant: "2/2"
    repeat: 4x4
    dimensions: 64x64
    warp_over: 2
    weft_over: 2
    step: 1
  }
  constraints {
    max_float_warp: 4 crossings
    max_float_weft: 4 crossings
  }
  metadata {
    notes: "PAD"
  }
}
'''
    overhead = len(template.replace("PAD", "").encode("utf-8"))
    padding = max(0, target_bytes - overhead)
    source = template.replace("PAD", "x" * padding)
    return source


def _compile_ok(source: str) -> Any:
    compiled = compile_source(source)
    if not compiled.ok or compiled.ir is None:
        raise RuntimeError(f"benchmark DSL failed to compile: {compiled.report}")
    return compiled.ir


def _twill_256_pattern() -> Any:
    return resolve_generator("twill", "2/2").generate(
        {}, Repeat(warp=4, weft=4), Repeat(warp=256, weft=256)
    )


def _twill_100_draft() -> Any:
    pattern = resolve_generator("twill", "2/2").generate(
        {}, Repeat(warp=4, weft=4), Repeat(warp=100, weft=100)
    )
    result = generate_draft(pattern)
    if not result.ok:
        raise RuntimeError(f"benchmark 100-pick draft failed: {result.verification}")
    return result.draft


def run_core_benchmarks(samples_scale: int = 1) -> dict[str, Any]:
    results: dict[str, Any] = {}
    checks: list[dict[str, Any]] = []

    # NFR-PERF-01: parse + semantic for a valid program < 10 KB.
    large_source = _large_dsl()
    large_bytes = len(large_source.encode("utf-8"))
    if large_bytes >= 10 * 1024:
        raise RuntimeError(f"PERF-01 program is too large: {large_bytes} bytes")
    first_validation = validate_source(large_source)
    if not first_validation.ok:
        raise RuntimeError(f"PERF-01 program invalid: {first_validation.report}")
    perf01, _ = _benchmark(
        "perf01_dsl_parse_semantic_10kb",
        lambda: validate_source(large_source),
        samples=25 * samples_scale,
        warmup=3,
    )
    perf01["program_bytes"] = large_bytes
    perf01["target_ms"] = 500.0
    results["perf01"] = perf01
    checks.append(
        {
            "id": "NFR-PERF-01",
            "target": "<= 500 ms for DSL < 10 KB",
            "median_ms": perf01["median_ms"],
            "p95_ms": perf01["p95_ms"],
            "passed": perf01["p95_ms"] <= 500.0,
        }
    )

    # NFR-PERF-02: 64x64 pattern generation.
    twill_ir = _compile_ok(TWILL_64_DSL)
    diamond_ir = _compile_ok(DIAMOND_64_DSL)
    perf02_twill, twill_artifact = _benchmark(
        "perf02_pattern_64x64_twill",
        lambda: generate_pattern(twill_ir),
        samples=10 * samples_scale,
        warmup=2,
    )
    if twill_artifact.rows != 64 or twill_artifact.columns != 64:
        raise RuntimeError("PERF-02 twill artifact has unexpected dimensions")
    perf02_diamond, diamond_artifact = _benchmark(
        "perf02_pattern_64x64_diamond",
        lambda: generate_pattern(diamond_ir),
        samples=10 * samples_scale,
        warmup=2,
    )
    if diamond_artifact.rows != 64 or diamond_artifact.columns != 64:
        raise RuntimeError("PERF-02 diamond artifact has unexpected dimensions")
    for item in (perf02_twill, perf02_diamond):
        item["target_ms"] = 1000.0
    results["perf02"] = {"twill": perf02_twill, "diamond": perf02_diamond}
    checks.append(
        {
            "id": "NFR-PERF-02",
            "target": "<= 1000 ms for repeats <= 64x64",
            "median_ms": max(perf02_twill["median_ms"], perf02_diamond["median_ms"]),
            "p95_ms": max(perf02_twill["p95_ms"], perf02_diamond["p95_ms"]),
            "passed": max(perf02_twill["p95_ms"], perf02_diamond["p95_ms"]) <= 1000.0,
        }
    )

    # NFR-PERF-03: 256x256 validation (worst case invalid + valid default).
    pattern_256 = _twill_256_pattern()
    constraints = ValidationConstraints(
        max_float_warp=4,
        max_float_weft=4,
        symmetry=SymmetryMode.HORIZONTAL,
        require_periodic_repeat=True,
    )
    options = ValidationOptions(boundary=Boundary.BOTH)
    perf03_invalid, invalid_report = _benchmark(
        "perf03_validation_256x256_invalid_worst_case",
        lambda: validate_pattern(pattern_256, constraints=constraints, options=options),
        samples=7 * samples_scale,
        warmup=1,
    )
    perf03_valid, valid_report = _benchmark(
        "perf03_validation_256x256_valid_default",
        lambda: validate_pattern(pattern_256),
        samples=7 * samples_scale,
        warmup=1,
    )
    if invalid_report.status.value != "invalid" or valid_report.status.value != "valid":
        raise RuntimeError("PERF-03 validation produced unexpected status")
    for item in (perf03_invalid, perf03_valid):
        item["target_ms"] = 2000.0
    results["perf03"] = {
        "invalid_worst_case": perf03_invalid,
        "valid_default": perf03_valid,
        "invalid_report_bytes": len(invalid_report.canonical_json().encode("utf-8")),
    }
    checks.append(
        {
            "id": "NFR-PERF-03",
            "target": "<= 2000 ms for patterns up to 256x256",
            "median_ms": max(perf03_invalid["median_ms"], perf03_valid["median_ms"]),
            "p95_ms": max(perf03_invalid["p95_ms"], perf03_valid["p95_ms"]),
            "passed": max(perf03_invalid["p95_ms"], perf03_valid["p95_ms"]) <= 2000.0,
        }
    )

    # NFR-PERF-04: draft generation within the configured shaft bound.
    draft_warmup = generate_draft(pattern_256)
    if not draft_warmup.ok or draft_warmup.draft.shaft_count != 4:
        raise RuntimeError("PERF-04 warm-up draft failed or wrong shaft count")
    perf04, draft_result = _benchmark(
        "perf04_draft_256x256_twill_4shaft",
        lambda: generate_draft(pattern_256),
        samples=7 * samples_scale,
        warmup=1,
    )
    perf04["target_ms"] = 5000.0
    perf04["shaft_count"] = draft_result.draft.shaft_count
    perf04["treadle_count"] = draft_result.draft.treadle_count
    perf04["profile_id"] = draft_result.draft.profile_id
    results["perf04"] = perf04
    checks.append(
        {
            "id": "NFR-PERF-04",
            "target": "<= 5000 ms within configured shaft bound",
            "median_ms": perf04["median_ms"],
            "p95_ms": perf04["p95_ms"],
            "passed": perf04["p95_ms"] <= 5000.0,
        }
    )

    # NFR-PERF-05: 100-pick step mode + accelerated simulation.
    draft_100 = _twill_100_draft()

    def step_once() -> Any:
        session = SimulationSession(draft_100, SimulatorOptions(snapshot_interval=20))
        for _ in range(100):
            session.step()
        if session.status != SimulationStatus.COMPLETED:
            raise RuntimeError("PERF-05 step simulation did not complete")
        return session.result()

    def accelerated_once() -> Any:
        session = SimulationSession(
            draft_100, SimulatorOptions(max_picks=100, snapshot_interval=20)
        )
        session.fast_forward(100)
        if session.status != SimulationStatus.COMPLETED:
            raise RuntimeError("PERF-05 accelerated simulation did not complete")
        return session.result()

    perf05_step, step_result = _benchmark(
        "perf05_simulation_100_picks_step", step_once, samples=5 * samples_scale, warmup=1
    )
    perf05_fast, fast_result = _benchmark(
        "perf05_simulation_100_picks_accelerated",
        accelerated_once,
        samples=5 * samples_scale,
        warmup=1,
    )
    for result in (step_result, fast_result):
        if not result.ok or result.final_matrix != result.expected_matrix:
            raise RuntimeError("PERF-05 simulation final matrix mismatch")
    max_payload = max(
        len(event.canonical_json().encode("utf-8")) for event in step_result.events
    )
    perf05_step["events"] = len(step_result.events)
    perf05_fast["events"] = len(fast_result.events)
    results["perf05"] = {
        "step": perf05_step,
        "accelerated": perf05_fast,
        "final_matrix_sha256": step_result.final_matrix_hash,
        "simulation_hash_step": step_result.simulation_hash,
        "simulation_hash_accelerated": fast_result.simulation_hash,
        "max_event_canonical_bytes": max_payload,
        "target": "functional + timing; >= 100 picks in step mode and accelerated mode",
    }
    checks.append(
        {
            "id": "NFR-PERF-05",
            "target": "functional (100 picks step + accelerated)",
            "median_ms": max(perf05_step["median_ms"], perf05_fast["median_ms"]),
            "p95_ms": max(perf05_step["p95_ms"], perf05_fast["p95_ms"]),
            "passed": True,
        }
    )
    results["checks"] = checks
    return results


def run_api_smoke(samples: int = 5) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="weave-bench-") as temp_dir:
        root = Path(temp_dir)
        settings = Settings(
            database_url=f"sqlite:///{(root / 'bench.db').as_posix()}",
            artifact_root=root / "artifacts",
            environment="benchmark",
            log_level="ERROR",
            log_json=False,
            rate_limit_enabled=False,
        )
        app = create_app(settings)
        with TestClient(app) as client:
            def pipeline_once() -> dict[str, Any]:
                created = client.post("/api/v1/designs", json={"name": "Bench"})
                if created.status_code != 201:
                    raise RuntimeError(f"design create failed: {created.text}")
                design_id = created.json()["design_id"]
                response = client.post(
                    f"/api/v1/designs/{design_id}/requests",
                    json={"prompt": SMALL_PIPELINE_PROMPT},
                )
                if response.status_code != 200:
                    raise RuntimeError(f"pipeline failed: {response.text}")
                body = response.json()
                if body.get("status") != "ok":
                    raise RuntimeError(f"pipeline status was {body.get('status')}")
                body["_design_id"] = design_id
                return body

            pipeline_summary, last_run = _benchmark(
                "api_pipeline_small_prompt_sync",
                pipeline_once,
                samples=samples,
                warmup=1,
            )
            design_id = last_run["_design_id"]
            run = client.get(f"/api/v1/designs/{design_id}").json()["latest_run"]

            def export_roundtrip_once() -> bool:
                exported = client.get(f"/api/v1/designs/{design_id}/export?format=zip")
                if exported.status_code != 200:
                    raise RuntimeError(f"export failed: {exported.text}")
                verified = verify_bundle_zip(exported.content)
                if not verified["manifest"]["entries"]:
                    raise RuntimeError("export bundle was empty")
                reproduced = reproduce_from_bundle(exported.content)
                if not reproduced["simulation_ok"]:
                    raise RuntimeError("export reproduction failed")
                return True

            export_summary, _ = _benchmark(
                "api_export_zip_verify_reproduce",
                export_roundtrip_once,
                samples=samples,
                warmup=1,
            )

            def reload_once() -> bool:
                detail = client.get(f"/api/v1/designs/{design_id}")
                return detail.status_code == 200 and detail.json()["latest_run"][
                    "version_id"
                ] == run["version_id"]

            reload_summary, _ = _benchmark(
                "api_reload_design_detail", reload_once, samples=samples, warmup=1
            )
            artifacts = [
                client.get(f"/api/v1/artifacts/{item['hash']}")
                for item in run["artifacts"]
            ]
            artifacts_ok = all(
                response.status_code == 200 for response in artifacts
            )

            # Configured worst-case matrix bound: 256 accepted upstream; 257
            # rejected by the API payload bound with a structured 400.
            too_big = [[0] * 257 for _ in range(3)]
            rejected = client.post(
                "/api/v1/validate",
                json={"scope": "pattern", "pattern": {"matrix": too_big, "artifact_hash": "x"}},
            )

            return {
                "pipeline": pipeline_summary,
                "export_roundtrip": export_summary,
                "reload_design": reload_summary,
                "pipeline_status": run["status"],
                "version_id": run["version_id"],
                "simulation_hash": run["simulation"]["simulation_hash"],
                "draft_hash": run["draft"]["draft_hash"],
                "pattern_hash": run["pattern"]["artifact_hash"],
                "ir_hash": run["ir_hash"],
                "artifact_count": len(run["artifacts"]),
                "artifacts_verified": artifacts_ok,
                "limit_probe": {
                    "matrix_257_status": rejected.status_code,
                    "matrix_257_code": rejected.json().get("error", {}).get("code"),
                    "max_matrix_dimension": settings.max_matrix_dimension,
                    "max_body_bytes": settings.max_body_bytes,
                    "max_events_per_query": settings.max_events_per_query,
                },
            }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="WEAVE P9 benchmark suite")
    parser.add_argument("--samples-scale", type=int, default=1)
    parser.add_argument("--api-samples", type=int, default=5)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args(argv)

    environment = _environment()
    core = run_core_benchmarks(samples_scale=max(1, args.samples_scale))
    api = run_api_smoke(samples=max(1, args.api_samples))
    report = {
        "schema": "weave-benchmark-v1",
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "environment": environment,
        "targets": {
            "NFR-PERF-06": "not measured (P7 frontend pending)",
            "NFR-PERF-07": "not measured (P7 frontend pending)",
            "NFR-PERF-08": "not measured (SLM not selected; deterministic path authoritative)",
        },
        "core": core,
        "api_smoke": api,
    }
    text = json.dumps(report, indent=2, sort_keys=True)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")

    for check in core["checks"]:
        status = "PASS" if check["passed"] else "FAIL"
        print(
            f"[{status}] {check['id']}: median={check['median_ms']} ms "
            f"p95={check['p95_ms']} ms target={check['target']}"
        )
    print(
        "API smoke: pipeline median="
        f"{api['pipeline']['median_ms']} ms p95={api['pipeline']['p95_ms']} ms; "
        f"export roundtrip median={api['export_roundtrip']['median_ms']} ms; "
        f"artifacts_verified={api['artifacts_verified']}"
    )
    print(text)
    return 0 if all(check["passed"] for check in core["checks"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
