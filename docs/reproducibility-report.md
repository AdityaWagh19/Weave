# WEAVE P9 Reproducibility and Recovery Report

Status (2026-12-25): **local reproducibility/recovery evidence complete** for
the local release candidate `0.1.0` (A8 local evidence; G9 is complete for the
local release candidate with the documented limitation that PostgreSQL/Docker
runtime was not executed — SQLite fallback + filesystem store tested,
PostgreSQL-compatible DDL/Alembic verified). P7 frontend integration is
complete separately (P7 commits `8e8baeb`/`4aa04b9`; live API/WebSocket covered
by Playwright E2E). The check ran on the current tree: P8 baseline commit
`9c11555`, P7 commits `8e8baeb`/`4aa04b9`, plus uncommitted P9 changes.
Environment: Windows 11, i5-11320H, 8 GB RAM,
Python 3.12.1, SQLite fallback, filesystem artifact store (see
[`benchmark-report.md`](benchmark-report.md) §1 for the exact package
versions).

Command executed:

```powershell
.venv\Scripts\python.exe scripts/reproducibility_check.py --work-dir <temp>\weave-p9-repro
```

Result: exit code `0`, `"ok": true`. Work directory was a local temporary
directory (not committed; artifacts/DBs are gitignored).

## 1. Scenario and source hashes

Prompt (verified deterministic baseline, non-creative 2/2 twill):

> A navy 2/2 twill scarf with a 4x4 repeat, 20 cm wide and 160 cm long, and a
> four-pick float limit.

Pipeline run through the API (`POST /api/v1/designs` then `POST
/api/v1/designs/{id}/requests`): status `ok`, design
`dsg_3e09d589437d47d1bfbebac4`, version `ver_2612411e6c304ff0a096caa6`, 14
immutable artifacts.

| Logical artifact | Hash |
|---|---|
| IR (`ir_hash`) | `8eed7da73d7601855d5e8dff4d0cd69c107191bdf0478d2d68dbe84478d5c2d1` |
| Pattern (`pattern_hash`) | `f515c19043285c768f86ab8b14d96e43b55d5bd399ae58ee92ce958b4874acdc` |
| Pattern validation report | `b543f281902fbbdd5907056befc25a8ce3da90e2d9eadff03ae5973a5f1a0e7f` |
| Draft (`draft_hash`) | `e6446f9f53dae5354a7757e236b529ba8b8f98384c5f8af25e9ea4791a05435c` |
| Simulation (`simulation_hash`) | `55f79aad922043375732f3c481752f5ff2b6de3a9ccbc9d5001009c99d644c16` |
| Final matrix hash | `01e2b8c1b11656a8266da1872f4b318ed0aee90065215daeeaba1ca5297128c9` |
| Preview content hash | `102097514c9212f70bad94486830a73603f2fd30d762018be2ec565522fb9ebc` |

All 14 artifacts downloaded through `/api/v1/artifacts/{hash}` matched their
SHA-256 and `size_bytes`.

## 2. Offline reproduction (same recorded versions)

Without the API, the script recompiled the exported DSL and re-ran each core
stage with the frozen versions (§4):

| Step | Reproduced value | Match |
|---|---|---|
| `compile_source(dsl_source)` → IR hash | `8eed7da7…5c2d1` | equal to source IR |
| `ir_from_document(run["ir"])` → parsed IR hash | `8eed7da7…5c2d1` | equal |
| `generate_pattern(ir)` → pattern hash | `f515c190…acdc` | equal |
| `validate_pattern_from_ir(pattern, ir)` → report hash | `b543f281…a0e7f` | equal |
| `generate_draft(pattern)` → draft hash | `e6446f9f…435c` | equal |
| `parse_draft_document(run["draft"])` + `simulate_draft` | `55f79aad…4c16` / matrix `01e2b8c1…28c9` | equal |

ZIP bundle export: SHA-256
`ecde21f7bccf5a4dd27678836cea025972d60e485990d359ae869a2fe14dbe7a`,
manifest verification passed (`verify_bundle_zip`), and
`reproduce_from_bundle` reproduced simulation hash `55f79aad…4c16`.

## 3. Backup, fresh restore and reload

`create_backup` produced `backup.zip` (19,314 bytes, SHA-256
`dff82fae993518023ef5a4afc275226fdafb99d8b71a2ed3d8a7975de26bcfcd`) with 14
artifacts and table counts including `designs: 1`, `design_versions: 1`,
`design_requests: 1`, `artifact_objects: 14`, `validation_reports: 3`,
`simulation_events: 24`, `simulation_runs: 1`, `weaving_drafts: 1`,
`loom_profiles: 1`, `compilation_artifacts: 1`, `pattern_artifacts: 1`,
`model_runs: 1`.

`restore_backup` into a **completely fresh SQLite DB + artifact store**:

- `ok: true`; `artifacts_restored: 14`; `artifacts_checked: 14`;
  `artifacts_ok: 14`; `missing: []`; `corrupt: []`; `missing_from_archive: []`.
- Restored API `/api/v1/ready` = 200; `GET /api/v1/designs/{id}` returned the
  same `version_id` and the complete hash chain matched the source (§1).
- All 14 restored artifact downloads matched SHA-256; restored ZIP export
  verified and reproduced simulation hash `55f79aad…4c16`; restored final
  matrix equals the source final matrix.
- Direct re-simulation from the restored DB draft artifact (`simulate_draft`)
  returned simulation hash `55f79aad…4c16` and final matrix hash `01e2b8c1…28c9`.

## 4. Frozen versions used

The script emits the version matrix: Python API `0.1.0`; artifact schema `1.0`;
DesignSpec schema `1.0`; model prompt template `p6-designspec-extract-1.5`;
model target schema `1.0`; grammar `1.0`; IR `1.0`; compiler `0.1.0`; pattern
generator/schema `1.0`/`1.0`; validator/validation schema/rule set
`0.1.0`/`1.0`/`1.0`; draft compiler/schema/algorithm
`0.1.0`/`1.0`/`1.0`; loom profile `1.0`; simulator `0.1.0`; state/event/
snapshot/simulation-result schemas `1.0`; creative motif/lowering/realization/
preview/session schemas `1.0`; backup format `weave-backup-v1`; Alembic revision
`0001_initial`. Canonical source references: [`release-checklist.md`](release-checklist.md)
§1. Timestamps are excluded from logical artifact hashes; no version changed
between source, export, backup and restore.

## 5. Related automated evidence and limitations

- `tests/api/test_backup_restore.py`: backup → fresh restore → reload → verify
  artifact hashes → re-simulate and compare simulation hash; restore refuses
  non-empty targets without `replace`; tampered backup archive rejected; backup
  of a corrupted artifact store refused.
- `tests/api/test_simulations.py::test_restart_marks_interrupted_and_reloads_completed`:
  restarting the app against the same DB/store marks active runs `interrupted`
  (not completed), preserves events/state, blocks commands until `reset`, then
  allows recovery; completed runs reload with identical hashes/events and
  WebSocket replay.
- `tests/api/test_db_persistence.py`: Alembic `0001_initial` migration and
  schema; versions are append-only new rows; integrity helpers and tamper
  refusal; PostgreSQL-compatible DDL compilation (not runtime execution).
- `tests/api/test_exports.py`: manifest hashes, tamper detection, round-trip;
  no prompt/events in bundles by default.
- **Not executed/verified:** PostgreSQL runtime, Docker Compose, a second
  platform (Linux/macOS), multi-worker deployment, or a clean-machine install.
  SQLite fallback + local filesystem store are the only executed storage
  configuration; G9/A8 claims are limited accordingly (G9/A8 complete for the
  local release candidate with these documented limitations).
