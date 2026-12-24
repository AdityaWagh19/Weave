# Domain Review Checklist

Status: **Deferred (future scope)** (owner, 2026-12-24, D-22); not an active
current-phase blocker. This page records the textile-domain claims that need an
expert signature before textile correctness can be claimed. It does not re-open
any confirmed decision. The software contract is built and tested against these
claims while they remain marked `provisional: true` and are not claimed as
domain-validated; review remains recorded for future scope.

Owner: project owner (Aditya Wagh), with a textile/weaving domain reviewer per SRS
assumption A-01. Review is an evidence obligation, not a blocker to starting the
software foundation.

## 1. What needs review, and what does not

| Class | Examples | Needs a textile reviewer? |
|---|---|---|
| Executable software conventions | Row/column orientation, `1=warp-over`, canonical JSON/hash rules, diagnostic codes, artifact envelope | No; backend/compiler owners sign off. |
| Textile formulas and reference matrices | D-11 structure constructions, float counting, draft equivalence, seam behavior | Yes. |
| Product decisions | Frozen structure list, training policy, thresholds | No; owner confirmed in `decisions.md` (D-17 as amended by D-20/D-21; D-09 unchanged). |

## 2. Claims to sign off

| ID | Claim | Evidence | Status |
|---|---|---|---|
| DR-01 | Matrix rows are picks and columns are ends; `1` means warp over weft. | `docs/domain-model.md` §1; `tests/domain/test_matrix.py` | Deferred (future scope) |
| DR-02 | Plain weave, 2/2 basket, 2/2, 2/1 and 3/1 twills are constructed by the documented formulas. | `tests/golden/structures.json` records `plain-2x2`, `plain-4x4`, `basket-2-2`, `twill-2-2`, `twill-2-1`, `twill-3-1` | Deferred (future scope) |
| DR-03 | A generated 8×8 region of a 4×4 2/2 twill is a valid tiling with a 4×4 fundamental repeat. | `twill-2-2-tiled-8x8`; D-03 | Deferred (future scope) |
| DR-04 | 5-end move-2 warp satin and its sateen complement are correct, including the one-binding-point-per-end/column rule. | `satin-5-move-2`, `sateen-5-move-2`; `docs/domain-model.md` §3 | Deferred (future scope) |
| DR-05 | 8-end move-3 satin is a valid generated region with the documented float profile. | `satin-8-move-3`; D-11/Q-04 | Deferred (future scope) |
| DR-06 | The 8×8 diamond and 8×4 herringbone constructions and their seam/reversal points are correct. | `diamond-8x8`, `herringbone-8x4`; `docs/domain-model.md` §4 | Deferred (future scope) |
| DR-07 | Float runs are directional and crossing counts match D-02, including cyclic wrap and warp/weft runs. | `tests/golden/floats.json`; `tests/domain/test_floats.py` | Deferred (future scope) |
| DR-08 | Threading, tie-up, treadling, direct lift plan and one-treadle-per-pick reconstruction are equivalent for the reference draft. | `tests/golden/drafts.json`; D-05/Q-01/Q-03 | Deferred (future scope) |
| DR-09 | The symmetry enum (`none`, `vertical`, `horizontal`, `both`, `point`) has the stated textile meaning. | `docs/domain-model.md` §5; D-15/Q-15 | Deferred (future scope) |
| DR-10 | The correction of the SRS 8×8/step-2/`balance: 2/2` example to the frozen 2/2 twill form is valid. | `docs/language-and-ir.md`; `docs/parser-spike.md`; D-11/Q-04 | Deferred (future scope) |

## 3. Sign-off format

For each ID, the reviewer records:

- decision: `accepted`, `accepted-with-note`, or `rejected`;
- reviewer name and date;
- reference (book, standard, mill practice, or sample);
- note or required correction;
- affected record IDs and commit/tag.

A rejection creates a documented correction and a new revision. It does not
silently change a confirmed decision; a decision change follows the process in
`docs/decisions.md`.

## 4. Exit criteria for P2/P3 (future scope)

The owner deferred DR-01..DR-10 review to future scope out of current-phase
gating on 2026-12-24 (D-22); these criteria apply when the review is resumed:

- DR-01..DR-10 are resolved or explicitly waived with an owner and date.
- Every record in `tests/golden/` is either signed off or retained as
  `provisional: true` with a documented limitation.
- The acceptance evidence does not claim textile certification from unit tests
  alone.
