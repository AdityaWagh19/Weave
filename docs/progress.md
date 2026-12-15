# WEAVE — Progress Dashboard

Living status tracker. Update after each task/phase with evidence links. Status
values: `Not started`, `In progress`, `Blocked`, `Done`, `Deferred`.

Last updated: 2026-12-15 (documentation baseline).

## 1. Current state

| Item | Status | Notes |
|---|---|---|
| Source SRS analysis | Done | SRS fully read (29 pages); requirements/decisions extracted. |
| Documentation baseline | Done | `docs/` created. |
| Implementation plans | Done | `plans/` created. |
| Environment capability profile | Done | `environment-and-training-profile.md`; measured 8 GB RAM / GTX 1650 4 GB. |
| Application implementation | Not started | Explicitly out of scope for this task. |
| Domain expert review | Not started | Critical; required before textile claims/golden data are final. |
| Repository/CI scaffold | In progress | Documentation repository initialized and pushed to GitHub (`main`); application scaffold/CI not started. |

## 2. Phase status

Phase IDs below are **plan phases** from `../plans/` (P0–P9), not the SRS §20.1 IDs.
In particular, plan P5 is the simulator and plan P6 is the SLM; see
`../plans/IMPLEMENTATION_ROADMAP.md` §1.1 for the mapping.

| Phase | Status | Evidence | Blocker |
|---|---|---|---|
| P0 — Domain contract & foundation | Not started | — | Decision gates D-01/D-02/D-03/D-05/D-06/D-11; domain reviewer. |
| P1 — DSL, compiler & IR | Not started | — | P0, D-04/D-06/D-10. |
| P2 — Pattern engine | Not started | — | P0/P1, D-11 structure registry. |
| P3 — Validation engine | Not started | — | P1/P2, D-02/D-03; Q-18 correction scope. |
| P4 — Draft generation & loom mapping | Not started | — | P2/P3, D-05, Q-01/Q-03/Q-09. |
| P5 — Loom simulator | Not started | — | P4, D-13. |
| P6 — NL intelligence & SLM | Not started | — | P1/P2, D-07/D-08/D-09/D-17; model/data availability; Q-19 cloud budget. |
| P7 — Visualization | Not started | — | P2/P3/P5, D-12; frontend scaffold. |
| P8 — Integration, persistence, API & exports | Not started | — | P1–P7; D-14/D-16. |
| P9 — Hardening, performance & acceptance | Not started | — | P8; final thresholds D-09. |

## 3. Acceptance gate status

| Gate | Status | Evidence |
|---|---|---|
| A1 Language | Not started | Thresholds open (D-09). |
| A2 Compiler | Not started | — |
| A3 Pattern engine | Not started | Domain definitions open (D-11). |
| A4 Validation | Not started | Float/repeat semantics proposed (D-02/D-03). |
| A5 Draft | Not started | Draft interpretation open (D-05/Q-01). |
| A6 Simulator | Not started | — |
| A7 Visualization | Not started | Reference scene/tolerance open (D-12/D-09). |
| A8 Reproducibility | Not started | Canonicalization proposed (D-10). |
| G9 Integration/data (derived) | Not started | — |
| G10 Quality/ops (derived) | Not started | — |

## 4. Decision status

| Decision | Status | Needed by |
|---|---|---|
| D-01 coordinate convention | Proposed | P0/P1 |
| D-02 float semantics | Proposed | P0/P3 |
| D-03 repeat semantics | Proposed | P0/P1/P2 |
| D-04 IR/pattern split | Proposed | P1/P2 |
| D-05 draft/treadle model | Proposed | P0/P4 |
| D-06 DSL grammar | Open/Proposed | P1/P6 |
| D-07 SLM role | Proposed | P6 |
| D-08 model/deployment | Open | P6 |
| D-09 thresholds | Proposed | P6/P7/P9 |
| D-10 units/canonicalization | Proposed | P1/P8 |
| D-11 structure definitions | Open | P0/P2 |
| D-12 3D abstraction | Proposed | P7 |
| D-13 simulation model | Proposed | P5/P8 |
| D-14 persistence/auth | Proposed (single-user R1) | P8 |
| D-15 correction engine | Open/Proposed deferral | P0/P3 (owner waiver) |
| D-16 export envelope | Proposed | P8 |
| D-17 compute/training envelope | Proposed | P0/P6 |
| Q-16 export priority conflict (§14.4 vs FR-EXP-002) | Open | P8 |
| Q-17 2D editor vs inspector scope | Open | P7 |
| Q-18 correction scope conflict (§19.1 vs FR-COR/§9.9) | Open | P0/P3 |
| Q-19 cloud GPU budget/provider | Open | P6 |

## 5. Next actions

1. Schedule the P0 domain/decision workshop; record approvals in
   `docs/decisions.md`.
2. Resolve the SRS scope conflicts with the project owner: correction engine
   (§19.1 vs FR-COR, Q-18/D-15), 2D editor scope (Q-17), and export priority
   (Q-16). Record approval/waiver in `docs/decisions.md`.
3. Obtain authoritative textile references and a reviewer for the R1 structure
   list; resolve D-11/Q-02.
4. Freeze the grammar surface (D-06) using a small parser spike; do not generate
   training data before it is frozen.
5. Create the application scaffold and CI only after P0 decisions are recorded;
   the documentation repository/remote is initialized now.
6. Run a model feasibility spike early (P0/P6) with the measured 4 GB GPU:
   0.5B LoRA first, 1.5B QLoRA smoke test second; de-risk D-07/D-08/D-09/D-17 and
   approve Q-19 before any paid cloud run.

## 6. Update rules

- Link evidence (test report, benchmark, PR, artifact hash) rather than writing
  "done" without proof.
- Mark a phase `Done` only when its completion criteria and required tests pass.
- If a decision changes, update `decisions.md`, requirements, design docs and the
  affected plans in the same change.
- Never mark an acceptance gate passed while its threshold is **Open**.
- Hardware limits may change the training method/model size, never the R1
  functional scope or validation strictness.
