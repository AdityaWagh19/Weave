# 02 — Architecture

Status: R1 architecture, extended by the creative weaving layer (D-18/D-19) and
the P6–P9 implementation evidence. Textile-specific formulae and golden matrices
remain provisional pending domain review (D-22). Related documents:
[language and compiler](04-language-and-compiler.md),
[operations and reproducibility](06-operations-and-reproducibility.md),
[security and privacy](07-security-and-privacy.md), and the decision register in
[implementation review](03-implementation-review.md).

## 1. Architectural goals

WEAVE is a local-first creative design system for shaft-based dobby weaving.
The architecture is built around a small number of non-negotiable properties:

- **One deterministic, testable core** from DSL → draft → simulation.
- **Model containment**: a language model may interpret natural language, but
  deterministic modules own correctness. Model output is untrusted data and can
  never bypass validation or mutate artifacts.
- **Weaving-specific creative depth** on the same deterministic core: rich
  DesignSpec → optional creative DSL/IR → motif/panel lowering → existing
  validation/draft/simulation, with structured capability limits and two
  distinct presentation layers.
- **Additive, optional creative extensions** so non-creative DesignSpec, DSL and
  IR bytes and hashes are preserved (D-18).
- **Immutable, versioned, hash-linked artifacts** with a single canonical IR.
- **Modular monolith for R1**: independently testable packages, one API service,
  one browser application, PostgreSQL-compatible metadata, replaceable artifact
  storage, and clear seams for future backends/providers.
- **No silent simplification**: ambiguous requests are clarified, unsupported
  requests are reported, invalid artifacts produce structured findings with
  coordinates, and unrealizable drafts produce capability errors.

## 2. System context and trust boundaries

```text
flowchart LR
  U[User / browser] -->|HTTPS or localhost| W[Web app<br/>React + Canvas/WebGL]
  W -->|REST /api/v1| A[API service<br/>FastAPI]
  A -->|WebSocket events| W
  A -->|SQL| DB[(PostgreSQL<br/>SQLite dev fallback)]
  A -->|artifact read/write| AS[(Artifact store<br/>filesystem / S3 seam)]
  A -->|inference adapter| INF[Inference adapter<br/>local model worker]
  DEV[Domain reviewer / QA] -->|golden corpus, decisions| A
  TRAIN[Offline training<br/>local or synthetic-only cloud] -->|adapters, manifests| INF
```

Trust boundaries:

- Browser input and model output are untrusted.
- DSL, IR, pattern, draft and simulator core code is trusted only after schema
  and semantic validation.
- Creative fields and declarations in DesignSpec, DSL and IR are untrusted typed
  data like all other input. Creative lowering and previews are deterministic
  and report limitations instead of silently simplifying intent (D-18/D-19).
- The inference component has **no** database, filesystem, shell or simulator
  tools. It returns structured JSON only.
- PostgreSQL and artifact storage are internal, least-privilege services.
- Cloud compute (D-20) is training/evaluation-sweep only, synthetic-only, and is
  absent from request-time topology.

## 3. Logical components and package boundaries

### 3.1 Component map

```text
flowchart TB
  subgraph Web["apps/web"]
    UI[Design workspace]
    V2[2D matrix + draft panels]
    V3[3D loom view]
    CPREV[Creative design preview]
    SIMC[Simulation controls]
    INSP[Artifact inspector / exports]
  end

  subgraph API["apps/api"]
    ROUTES[REST routes + validation]
    ORCH[Pipeline orchestrator]
    WSHUB[WebSocket hub]
    SESS[Simulation session manager]
    EXP[Export service]
    REPO[Repositories / unit of work]
  end

  subgraph Core["packages/* (pure Python)"]
    DOM[domain]
    DSL[dsl: grammar, parser, AST, semantic]
    COMP[compiler: IR, lowering]
    PAT[patterns: generators, transforms, metrics]
    VAL[validation: rules, automata, reports]
    DRF[drafts: threading, tie-up, treadling, mapping]
    SIM[simulator: state machine, events, replay]
    LANG[language: DesignSpec, gateway, emitter]
    DES[design: motifs, lowering, preview, session]
    VIS[visualization: render specs]
  end

  subgraph ML["ml/*"]
    DATA[data generation + datasets]
    TRAIN[training / adaptation]
    EVAL[evaluation]
    INFAD[inference adapter]
  end

  UI --> ROUTES
  V2 --> ROUTES
  V3 --> WSHUB
  CPREV --> ROUTES
  SIMC --> ROUTES
  INSP --> ROUTES
  ROUTES --> ORCH
  ORCH --> LANG
  ORCH --> DSL
  ORCH --> COMP
  ORCH --> PAT
  ORCH --> VAL
  ORCH --> DRF
  ORCH --> SIM
  ORCH --> DES
  ORCH --> REPO
  ORCH --> INFAD
  LANG --> DSL
  LANG --> COMP
  DES --> LANG
  DES --> PAT
  DES --> VAL
  DES --> DRF
  DES --> SIM
  SESS --> SIM
  WSHUB --> SESS
  REPO --> Core
  ROUTES --> EXP
  TRAIN --> DATA
  EVAL --> INFAD
```

### 3.2 Component responsibilities

| Component | Responsibility | Key inputs | Key outputs |
|---|---|---|---|
| Web app | Design workspace, assumption/clarification review, artifact inspection, 2D/3D loom views, creative preview, simulation controls, exports | User actions, API artifacts/events | Requests, approved assumptions, local exports |
| API routes | Versioned HTTP contract, bounds/schema validation, correlation IDs, optional rate limits | HTTP/JSON, WebSocket | JSON, structured errors, event stream |
| Orchestrator | Sequences interpret → DSL → compile → pattern → validate → draft → simulate and creative lowering/preview/session flows; enforces stage preconditions; persists artifacts | Design request/commands | Artifact references, run status |
| Language gateway | Normalizes prompt, calls adapter, validates DesignSpec schema (including optional creative fields), manages clarification/assumption provenance, invokes deterministic DSL emitter | Prompt, supported vocabulary | DesignSpec, model run provenance |
| DSL emitter | Validated DesignSpec → canonical DSL via frozen grammar/registry; emits creative declarations only when present | Validated DesignSpec | DSL source |
| Inference adapter | Abstracts request-time local model; timeout/retry/repair bounds; no tools; ML libraries outside deterministic core | Prompt/messages, schema | Validated structured candidate |
| DSL front end | Lex, parse, AST, source spans, syntax diagnostics | DSL source | AST + diagnostics |
| Semantic analyser | Registry, parameter, type, unit, colour, loom, repeat and creative-declaration checks | AST, registries | Semantic model/diagnostics |
| IR builder | Canonical immutable IR + hash/provenance; optional `creative` section omitted when absent | Semantic model | WeaveIR |
| Pattern engine | Matrix generation, transforms, repeat/fundamental metadata | IR structure parameters | PatternArtifact |
| Validation engine | Rule registry, float automata, repeat/symmetry/conflict/draft/loom/simulation rules | IR, pattern, draft, profile | ValidationReport |
| Draft compiler | Threading, lift plan, tie-up/treadling, reconstruction, capability checks | PatternArtifact, LoomProfile | DraftArtifact |
| Simulator | Legal phase transitions, pick commits, events, snapshots, replay, final comparison | DraftArtifact, profile, options | LoomState, events, final matrix |
| Simulation session manager | Owns active simulation sessions, serializes commands, fans out events, persists hooks | Commands, simulator | State/events |
| `weave-design` | Deterministic motifs, creative lowering, `DesignPreview` + SVG, `DesignSession`; reuses the core pipeline | Creative DesignSpec/IR, base pattern | Lowered pattern, preview, limitations |
| Repositories | SQL metadata + artifact-store access, transactions, version queries | Domain artifacts | Persisted records/URIs/hashes |
| Export service | `.weave`, JSON/ZIP bundle, CSV, SVG, PNG; PDF is deferred | Artifacts | Downloads/streams |
| Visualization package | Backend render specifications (axis legends, colour maps, camera presets) shared with the frontend | IR/pattern/draft/state | Render spec JSON |

### 3.3 Two simulation/preview layers

| Layer | Purpose | Pipeline | State machine |
|---|---|---|---|
| Pipeline-driven loom simulation | Show how the drafted pattern executes on the dobby loom | PatternArtifact → DraftArtifact → P5 discrete-event simulator → 2D matrix/draft + simplified 3D loom view (D-12) | P5 simulator phases/picks (`LoomState`), managed by simulation session manager |
| Creative design preview (D-19) | Show the designed cloth as a creative object: motif, colour, placement on fabric/panel/garment context | `DesignPreview` built by `weave-design` from lowered PatternArtifact + creative intent + limitations → deterministic SVG | None at render time; generated from a DesignSession run |
| Creative workflow (`DesignSession`, D-19) | Interpret, clarify, patch, validate, realize and preview creative designs | Contained LanguageGateway → DesignSpec → deterministic emitter/compiler → creative lowering → validation → draft → simulation → preview | Separate deterministic DesignSession state machine |

The creative preview does not replace loom simulation or the 2D/3D views.
`DesignSession` is not a second loom simulator; the two state machines and their
artifacts remain separate.

### 3.4 Module dependency rules

```text
apps/web  ──HTTP/WS──>  apps/api  ──>  packages/*
                                  ──>  ml/inference (adapter only)

packages/domain        <- no dependency on other packages (base types/units/errors)
packages/dsl           -> domain
packages/compiler      -> domain, dsl
packages/patterns      -> domain, compiler
packages/drafts        -> domain, compiler, patterns
packages/validation    -> domain, compiler, patterns, drafts (read-only)
packages/language      -> domain, dsl, compiler (independent of weave-design)
packages/simulator     -> domain, patterns, validation, drafts
packages/design        -> domain, dsl, compiler, patterns, validation, drafts, simulator, language
packages/visualization -> domain, compiler, patterns, drafts, simulator (specs only)
```

Rules:

- Core packages do not import FastAPI, SQLAlchemy, HTTP, frontend code or model
  SDKs; they operate on plain dataclasses/Pydantic models and arrays.
- The API layer owns orchestration and persistence; core modules never write to
  the database or artifact store directly.
- Generators, validators, transformations and loom backends register through
  explicit interfaces.
- The simulator consumes a compiled draft, never a raw prompt.
- Inter-module payloads are schema-validated and versioned.
- The frontend may give immediate visual feedback but never authoritative
  validation or simulation state.
- `weave-language` must not depend on `weave-design`; creative orchestration
  lives in `weave-design`, which wraps the gateway (D-19).
- Creative extras remain optional and additive; when absent, canonical
  non-creative bytes/hashes and P6 fixtures are unchanged (D-18).

### 3.5 Core interfaces (conceptual contracts)

```python
class PatternGenerator(Protocol):
    def supports(self, family: str, variant: str, params: Mapping) -> SupportResult: ...
    def validate_parameters(self, params: Mapping, repeat: Repeat,
                            dimensions: Dimensions | None = None) -> list[Diagnostic]: ...
    def generate(self, params: Mapping, repeat: Repeat,
                 dimensions: Dimensions | None = None) -> PatternArtifact: ...
    def describe(self, artifact: PatternArtifact) -> StructureMetadata: ...

class ValidationRule(Protocol):
    rule_id: str
    def applies(self, scope: ValidationScope) -> bool: ...
    def evaluate(self, ctx: ValidationContext) -> list[Finding]: ...

class LoomBackend(Protocol):  # future-facing seam
    def profile(self) -> LoomProfile: ...
    def realize(self, pattern: PatternArtifact, profile: LoomProfile) -> DraftArtifact: ...
    def verify(self, draft: DraftArtifact, pattern: PatternArtifact) -> DraftVerification: ...
```

## 4. Domain model

### 4.1 Matrix convention (D-01)

| Aspect | Convention |
|---|---|
| Rows | Weft picks, index `j`, `0..P-1` |
| Columns | Warp ends, index `i`, `0..E-1` |
| Cell value | `1` = warp end over weft pick; `0` = weft over warp end |
| Encoding string | `warp_over=1` |
| Origin | First pick, first end |
| Display | Renderers map to screen; no core module infers orientation from layout |
| Repeat | Declared tile plus fundamental period when computable |
| Expansion | Exact tiling of the declared repeat; never silently resized |

For `M ∈ {0,1}^(P×E)`, `M[j,i] = 1` means warp end `i` is over weft pick `j`.
The plain 2×2 reference is `10` / `01`, i.e. `M[j,i] = 1` iff `(i + j) mod 2 == 0`.
Every artifact carrying a matrix carries `rows`, `columns`, `encoding`, the
declared repeat and, when known, the fundamental repeat. Orientation metadata is
mandatory; a matrix without it is invalid.

Invariants: positive integer dimensions within bounds; values exactly `0`/`1`;
generated shape equals declared rows/columns and is an integer multiple of the
declared repeat; the fundamental period divides the declared repeat; tiling the
fundamental repeat reproduces the matrix; a draft reconstructed from the matrix
reproduces it exactly.

### 4.2 Yarn systems and units (D-10)

| Field | Type | Rules |
|---|---|---|
| `system` | `warp` \| `weft` | Required |
| `material` | normalized vocabulary | Optional: `cotton`, `wool`, `silk`, `synthetic`, `unknown` |
| `colours` | list of normalized colour refs | Required for rendering if specified |
| `colour_repeat` | ordered colour refs | Must resolve against `colours` and compose with the axis repeat |
| `linear_density` | value + unit (`tex`, `denier`) | Optional; unit required; denier normalized to tex |
| `diameter` | value + unit | Optional; not used for physical validation in R1 |
| `density` | value + unit (`ends_per_cm`, `picks_per_cm`) | Optional; no unitless density |
| `repeat_sequence` | ordered yarn/material identifiers | Optional; same composition rules |

Colours normalize to a palette key or lowercase `#RRGGBB`; unknown names are
errors, never passed through to CSS. Canonical units: length in `cm`; warp
density in `ends_per_cm`; weft density in `picks_per_cm`; linear density in `tex`
(or integer deci-tex); float length in crossings; matrix indices 0-based;
colours as palette key/lowercase hex. NaN, infinity, negative dimensions,
zero/negative repeats and unsupported units are rejected. R1 supports exactly one
warp system and one weft system; multi-layer/multi-system structures are
deferred.

### 4.3 Structure registry (D-11) and repeat compatibility (D-03)

| Family | R1 variant(s) | Parameters | Structural unit / accepted repeat |
|---|---|---|---|
| Plain | `plain` | repeat, colour sequences | 2×2; even warp/weft ≥ 2×2 |
| Basket | `2/2` | repeat | 4×4; whole multiple of 4×4, blocks fixed 2×2 |
| Twill | `2/2`, `2/1`, `3/1` | repeat `n`, step `s`, warp-over run `k`, weft-over run, direction | `n` = 4, 3, 4; whole multiple of `n×n` |
| Satin/sateen | 5-end move 2; 8-end move 3 | repeat `n`, move `s`, face `warp`/`weft` | exactly `n×n` (5×5 or 8×8) |
| Diamond | derived twill | base twill params, repeat `n`, block | 2n×2n; whole multiple; `block` must equal `n` |
| Herringbone | derived twill | base twill, block width `b` (default 4) | 2b×n; whole multiple |

Deferred and **not** R1 claims: rib, broken twill, arbitrary satin moves, 1/3 and
3/3 twills, multi-layer structures. Unknown structure names are semantic errors.
Generator parameters are frozen: twill `2/2 = (n4, s1, k2)`, `2/1 = (n3, s1, k2)`,
`3/1 = (n4, s1, k3)`; `step` must be 1; direction defaults to `right`. Satin
supports only the two named move/end combinations. `block_width` in D-11 is
spelled `block` in the frozen DSL and parameter echo.

Formulae frozen by P2:

```text
plain:       M[j,i] = 1 if (i + j) mod 2 == 0 else 0
basket 2/2:  M[j,i] = plain(floor(j/2), floor(i/2))
twill:       M[j,i] = 1 if ((i - s*j) mod n) < k else 0   # direction right; left uses (i + s*j)
satin:       M[j,i] = 0 if (i - s*j) mod n == 0 else 1    # warp face; weft face is the complement
```

Diamond builds a `2n×2n` block from `[[T, mirror_cols(T)], [mirror_rows(T),
mirror_rows(mirror_cols(T))]]`. Herringbone has a `2b×n` block with even column
blocks in the base direction and odd blocks reversed (`i_local = i mod b`). Seam
behaviour is golden-tested. Reference matrices: plain 2×2 `10/01`; twill 2/2 4×4
`1100/0110/0011/1001`; twill 2/1 3×3 `110/011/101`; twill 3/1 4×4
`1110/0111/1011/1101`; basket 2/2 4×4 `1100/1100/0011/0011`; satin 5-end move 2
warp face `01111/11011/11110/10111/11101`.

The pattern generator verifies declared repeat is a whole multiple of the
structural unit and requested generated dimensions are a whole multiple of the
declared repeat (default: one repeat). Declared repeat and generated dimensions
are capped at 256×256 by default. Incompatible requests produce structured
`DSL_SEMANTIC_INVALID_*` / `PATTERN_INVALID_*` diagnostics; they are never
silently resized.

### 4.4 Symmetry (D-06/Q-15)

| Mode | Matrix identity over declared repeat `p×e` | Meaning |
|---|---|---|
| `none` | — | No symmetry asserted |
| `vertical` | `M[j,i] = M[j, e-1-i]` | Mirror across vertical axis (columns reverse) |
| `horizontal` | `M[j,i] = M[p-1-j, i]` | Mirror across horizontal axis (rows reverse) |
| `both` | both identities | Symmetric across both axes |
| `point` | `M[j,i] = M[p-1-j, e-1-i]` | 180° point reflection |

The validator reports the mode/axis and the first mismatching cell pair. Odd
dimensions keep their centre row/column fixed; no centre is dropped or invented.

### 4.5 Transformations (P2)

All operations return a new immutable artifact, record ordered provenance in
`transformations`, and leave the prior artifact unchanged. Coordinates are rows
= picks, columns = ends.

| Operation | Value | R1 semantics | Metadata / repeat effects |
|---|---|---|---|
| Tile | `{warp: W, weft: H}`, integers ≥ 1 | Repeat matrix by W columns and H rows | Declared repeat unchanged; dimensions grow within bounds |
| Mirror | `vertical`, `horizontal`, `both`, `point` | Reverse columns, rows, or both | Declared repeat unchanged; affected `colour_repeat`/`repeat_sequence` reversed |
| Rotate | `90`, `180`, `270` | Clockwise in matrix coordinates; 90/270 swap shape | 90/270 swap repeat axes and warp/weft yarn systems; density units convert; 90° new warp = reversed old weft, new weft = old warp; 180° both systems reversed; 270° new warp = old weft, new weft = reversed old warp |
| Reverse | `warp`, `weft`, `both` | Reverse columns/rows | Affected yarn sequence metadata reversed |
| Offset | `{warp: W, weft: H}` or bare non-negative int | Shift content right/down with wrap-around | Repeat/dimensions unchanged; sequence metadata shifted by same index mapping |

Block composition is deferred to v1.1 and rejected as unsupported. Transformation
history is ordered (repeated operations valid) and limited to 16 steps. Any
transform that cannot preserve exact tiling, symmetry or sequence composition
produces a structured error (`PATTERN_INVALID_TRANSFORM`,
`PATTERN_LIMIT_EXCEEDED`) and no artifact. Non-empty colour/repeat sequences must
compose with the declared repeat axis (one length divides the other).

### 4.6 Float definition (D-02)

- **Warp float:** maximal run of consecutive `1`s in a column; counted in
  crossings.
- **Weft float:** maximal run of consecutive `0`s in a row.
- A run of `L` is legal for limit `K` iff `L <= K`; `K+1` is the first violation.
  Warp and weft limits are independent.
- Boundary modes: `linear` (finite matrix edges do not wrap), `cyclic` (validate
  the fundamental repeat with wrap-around), `both` (default; report separately).
  `require_periodic_repeat = true` upgrades `linear` to `both`.
- Implementation: deterministic scan / parameterized DFA with states `q0` (no
  run), `q1..qK` (run length 1..K), `qReject` (violation). Cyclic runs spanning
  the seam report full span, boundary flag and a length capped at the cycle
  size (a uniform cycle has length `n`, never `2n`).

### 4.7 Draft and loom model (D-05)

| Concept | Representation | Meaning |
|---|---|---|
| Threading `T` | `T[i] = shaft_id` | Warp end `i` is controlled by one shaft |
| Lift plan `L` | `L[j] = {shaft_id, ...}` | Shafts raised for pick `j` |
| Tie-up `U` | `U[t] = {shaft_id, ...}` | Shafts raised by treadle `t` |
| Treadling | `treadle[j]` | One treadle per pick in R1 |
| Reed metadata | beat-up flag, sequential pick progression, optional width | Simulation control metadata only; not a physical reed model |
| Loom profile | capacities and supported operations | Capability boundary |

Reconstruction: `M[j,i] = 1` iff `T[i] ∈ L[j]`; when treadle realization is used,
`L[j] = U[treadle[j]]`.

Draft validity requires: every shaft/treadle reference exists in the profile;
every warp end has exactly one threading; every pick resolves to a legal lift
set; reconstructed matrix equals the source matrix; counts are within profile
bounds; if direct lift plans are unsupported and no treadle realization exists,
the draft fails with a capability error. Any mismatch blocks simulation.

**Shaft assignment** groups ends by identical column signature (bit vector of
the column). The number of distinct signatures is the exact minimum shaft count;
different signatures can never share a shaft. With `heddle_capacity`, groups are
split into chunks of that capacity, creating additional shafts with the same
signature. Shaft IDs are 1-based and assigned in first-occurrence order by end.

**Treadle realization** creates one treadle per distinct lift set, with tie-up
equal to that set and a treadling sequence. The direct lift plan is canonical
execution form and is always produced. Treadle realization is additional and is
produced when supported/requested; `auto` falls back to direct-only when the
profile lacks treadle capacity, with a recorded warning. A shortage of shafts or
treadles is a capability error with exact required/available counts; the compiler
never drops lifts or merges distinct sets. Multiple simultaneous treadles and
conventional tie-up minimisation are deferred post-R1 (D-05/Q-03).

`LoomProfile` fields (versioned; `profile_version`): `profile_id`,
`profile_version`, `loom_type = "dobby"`, `min_shafts`/`max_shafts` (1..24,
defaults 2..24), `min_treadles`/`max_treadles` (0..24), optional positive
`heddle_capacity` per shaft and `reed_width_mm`, `max_picks` (1..4096, default
4096), `max_repeat_warp`/`max_repeat_weft` (1..256 each), boolean
`supports_direct_lift_plan`, `supports_treadle_tie_up`, `supports_empty_lift_sets`
(default false), and derived `supported_operations`. At least one realization
must be supported. Seeded R1 profiles (version `1.0`): `r1-default` (2..24
shafts, 0..24 treadles), `dobby-4`, `dobby-8`, `dobby-16`; all allow 4096 picks
and 256×256 repeats, support both realizations, leave heddle/reed/empty-lift
unconfigured/false. These are software bounds for tests and demos, not hardware
claims. Optional limits are enforced only when configured; values are never
silently clamped.

`DraftArtifact` is immutable and hash-linked to pattern and profile. Canonical
fields include `draft_id = "drf_" + draft_hash[:24]`, `pattern_id`,
`pattern_hash`, the full profile document and `loom_profile_ref` (id, version,
hash), `profile_selection` (`auto`/`explicit`), `realization`, dimensions, shaft
and treadle counts, 1-based threading, ascending lift plan, optional tie-up and
treadling, optional reed metadata, compiler/algorithm versions, warnings and
provenance (including per-pick source-row links and
`domain_review_status = "domain-review-pending"`). Treadle IDs are 1-based while
matrix coordinates stay 0-based.

Worked 2/2 twill 4×4 example:

```text
matrix:     1100 / 0110 / 0011 / 1001
signatures: end0 1001, end1 1100, end2 0110, end3 0011
threading:  [1, 2, 3, 4]
lift plan:  [[1,2], [2,3], [3,4], [1,4]]
treadles:   {"1":[1,2], "2":[2,3], "3":[3,4], "4":[1,4]}
treadling:  [1, 2, 3, 4]
profile:    auto selects dobby-4
```

An 8×8 generated region from a 4×4 declared repeat uses the same four shafts and
four treadles; the pattern reports a 4×4 fundamental repeat inside the 8×8
expansion.

### 4.8 Determinism and provenance

A pattern artifact is reproducible from its recorded IR hash, generator
family/variant/version, effective parameter echo, declared and fundamental
repeat, ordered transformation history, encoding, canonical matrix bytes/hash,
warnings and domain-convention notes. Identical inputs and versions produce
identical canonical bytes and hashes across runs and supported platforms.
Timestamps, cache paths, rendering and event timing are excluded from hashes.
Draft determinism follows the same canonical rule. Simulation replay with the
same draft, profile, simulator version, options and initial state produces
identical ordered logical transitions and final matrix; timestamps and animation
timing are excluded from logical identity.

## 5. Data and artifact architecture

### 5.1 Artifact chains

```text
DesignRequest (prompt, normalized spec, assumptions)
  └─ WeaveProgram (DSL source, grammar version, source hash)
      └─ CompilationArtifact (AST ref, WeaveIR hash, compiler version)
          └─ PatternArtifact (matrix, dimensions, declared/fundamental repeat,
              encoding, generator/transform provenance)
              ├─ ValidationReport (scope=pattern)
              └─ DraftArtifact (threading, tie-up, treadling, lift plan, profile)
                  ├─ ValidationReport (scope=draft)
                  └─ SimulationRun (config, events, final state)
                      └─ ValidationReport (scope=simulation/final comparison)
```

Creative layer (additive/optional, D-18/D-19):

```text
DesignSpec (1.0 + optional application, physical_dimensions, colourways,
            motifs, panels, construction)
  └─ WeaveProgram (optional design/physical/colourway/motif/panel/construction
      declarations; omitted when non-creative)
      └─ WeaveIR (1.0 + optional creative section)
          └─ base PatternArtifact
              └─ creative lowering → lowered PatternArtifact
                   (+ applied placements, repeat warnings, CapabilityLimitations)
                  ├─ ValidationReport → DraftArtifact → SimulationRun
                  └─ DesignPreview → deterministic SVG
```

Artifacts are immutable; edits create new versions. `DesignBundle` is a manifest
linking the accepted version set and artifact hashes.

### 5.2 Ownership, mutability and versions

| Artifact | Owner | Mutability | Version fields |
|---|---|---|---|
| DesignRequest/DesignSpec | Language gateway | Immutable revision | schema 1.0; optional creative fields omitted when absent; model/prompt-template |
| WeaveProgram | DSL front end / user | Immutable revision | grammar version, source hash |
| AST | Compiler | Derived, cacheable | parser version, source hash |
| WeaveIR | Compiler | Immutable | ir_version, compiler_version, optional creative section |
| PatternArtifact | Pattern engine | Immutable | generator_version, ir_hash, transform history |
| Lowering/realization results | `weave-design` | Immutable/derived | schema, base/lowered pattern hashes, limitations |
| DesignPreview | `weave-design` | Immutable | preview schema, preview_id/content hash, base/lowered hashes |
| DesignSession events | `weave-design` | Append-only | session schema, spec hash, gateway/model run refs |
| ValidationReport | Validation engine | Immutable | validator_version, artifact_hash, rule set |
| DraftArtifact | Draft compiler | Immutable | draft compiler version, pattern_hash, profile version |
| LoomProfile | Configuration | Versioned | profile_version |
| SimulationRun/Event | Simulator | Append-only | simulator_version, draft/profile versions |
| ModelRun | Language gateway | Append-only | model ID, adapter, decoding config, prompt template |

### 5.3 Canonicalisation and hashing (D-10)

- Hashes are lowercase 64-character SHA-256 hex digests with no algorithm prefix.
- UTF-8 JSON with sorted keys and no insignificant whitespace; no timestamps or
  volatile metadata in hashed identity; numeric identity is integers or
  canonical decimal strings.
- `artifact_hash = sha256(canonical_json(identity))`; IDs are a prefix plus the
  first 24 hex characters (`pat_`, `drf_`, `val_`, `evt_`, `mr_`, `ds_`).
  Identity documents exclude the ID and hash fields themselves.
- `PatternArtifact.to_document()` is the canonical readable document;
  `from_document` accepts `declared_repeat` only as a read alias for `repeat`
  (never both), validates recorded rows/columns/dimensions/encoding, recomputes
  identity and hash, and rejects unknown fields or tampering.
- Draft hash identity covers parent `pattern_hash`, full profile document and
  profile hash, selection, realization, counts, threading, lift plan,
  tie-up/treadling, reed metadata, versions, warnings and provenance.
- `ValidationReport` identity covers all fields except `report_id`, `report_hash`
  and `created_at`; findings are canonically sorted; reloading cannot upgrade an
  invalid/inconclusive report to valid.
- Raw numeric arrays may be used internally; the canonical serialized form is
  what gets hashed. A future binary matrix container must keep header/hash rules.

Golden `plain-2x2` PatternArtifact document (generated by `weave compile` plus
pattern generation):

```json
{
  "artifact_type": "pattern",
  "schema_version": "1.0",
  "ir_hash": "bd73fd653a39f31684592ad73372b4b566349b10f8d85ed9c6b668c22df76033",
  "rows": 2,
  "columns": 2,
  "dimensions": {"warp": 2, "weft": 2},
  "encoding": "warp_over=1",
  "repeat": {"warp": 2, "weft": 2},
  "fundamental_repeat": {"warp": 2, "weft": 2},
  "matrix": ["10", "01"],
  "generator": {"family": "plain", "variant": "plain", "version": "1.0"},
  "parameters": {},
  "transformations": [],
  "yarn_systems": {
    "warp": {
      "material": "cotton",
      "colours": ["blue", "white"],
      "colour_repeat": ["blue", "white"],
      "repeat_sequence": [],
      "density": {"amount": 24, "unit": "ends_per_cm"}
    },
    "weft": {
      "material": "cotton",
      "colours": ["white"],
      "colour_repeat": [],
      "repeat_sequence": [],
      "density": {"amount": 20, "unit": "picks_per_cm"}
    }
  },
  "warnings": [],
  "pattern_id": "pat_185e323dfb2e353670e30e3d",
  "artifact_hash": "185e323dfb2e353670e30e3d0d3ca396fbf03761904bcfe8bf53ae5b64c56d81"
}
```

P2 `describe()` deterministically derives `distinct_column_signatures`,
`distinct_lift_sets`, estimated shafts/treadles, linear and cyclic max floats,
limitations, convention notes and `domain-review-pending` status; it does not
claim textile validity. Golden drafts live in `tests/golden/p4-drafts.json`;
validation goldens in `tests/golden/validations.json`.

### 5.4 Persistence and artifact store

Architectural schema (proposed metadata model; small relational rows, blobs in
the artifact store):

```text
projects(id, name, created_at, updated_at)
design_requests(id, project_id, prompt, normalized_spec_json, assumptions_json,
                clarifications_json, model_run_id, created_at)
weave_programs(id, project_id, design_request_id, dsl_source, grammar_version,
               source_hash, created_at)
compilation_artifacts(id, program_id, ast_uri, ir_uri, ir_hash, compiler_version, created_at)
pattern_artifacts(id, compilation_id, matrix_uri, pattern_hash, rows, columns,
                  repeat_warp, repeat_weft, encoding, generator_version,
                  transformations_json, created_at)
validation_reports(id, artifact_hash, scope, status, report_uri, report_hash,
                   validator_version, created_at)
weaving_drafts(id, pattern_hash, draft_uri, draft_hash, loom_profile_id,
               shaft_count, treadle_count, draft_compiler_version, created_at)
loom_profiles(id, profile_id, version, profile_json, created_at)
simulation_runs(id, draft_id, status, config_json, final_state_uri,
                final_matrix_hash, simulator_version, created_at, completed_at)
simulation_events(id, simulation_id, sequence_number, event_type, pick_index,
                  payload_uri, created_at, UNIQUE(simulation_id, sequence_number))
model_runs(id, model_id, model_version, adapter_version, prompt_template_version,
           decoding_json, input_hash, output_hash, latency_ms, created_at)
artifact_objects(hash PRIMARY KEY, uri, media_type, size_bytes, created_at)
```

As-built P8 tables are a superset/rename: `designs`, `design_requests`,
`design_versions`, `weave_programs`, `compilation_artifacts`, `pattern_artifacts`,
`validation_reports`, `weaving_drafts`, `loom_profiles`, `simulation_runs`,
`simulation_events`, `model_runs`, `artifact_objects`, `operations`,
`idempotency_keys`. Large documents/matrices/events/snapshots live in the
artifact store; tables hold hashes, URIs, sizes, media types, small JSON and
linkage constraints. New requests/runs append rows; previous versions remain
recoverable and hash-verifiable. SQLite is the tested local fallback; the schema
uses portable SQLAlchemy types and is PostgreSQL-compatible, while PostgreSQL and
Docker Compose runtime were not executed in the reference environment (G9
limitation).

Artifact store interface: `put`, `get`, `exists`, `delete_unreferenced`. R1 uses
a filesystem root with layout `sha256/<digest[:2]>/<digest[2:4]>/<digest>`,
written via a unique temp file + fsync + atomic `os.replace`, with digest
verification on reads (missing/corrupt rejected). An `S3CompatibleArtifactStore`
adapter seam exists (inject a boto3-compatible client); DB rows store URI/hash
metadata and never assume a local path. `ArtifactService.delete_unreferenced` is
maintenance-only and refuses digests referenced by design versions or simulation
runs.

## 6. API architecture

### 6.1 REST conventions

- Base path `/api/v1/`; JSON only; versioned route prefix.
- Every response carries `X-Request-ID` and `X-Correlation-ID`; errors use a
  stable envelope with `code`, `message`, `stage`, `details`, `findings`,
  `correlation_id`. Validation/compile failures return structured findings, not
  stack traces.
- Pydantic request/response models plus body/string/list/matrix bounds.
- Long-running operations (for example `async=true` design requests) return an
  operation ID and status via `/operations/{id}`. Small deterministic calls may
  complete synchronously.
- HTTP status mapping: `400` request/bounds; `404` not found; `409` state or
  idempotency conflict; `413` oversized body; `422` DSL/design/validation/draft/
  capability/export semantic errors; `429` rate limited; `500` integrity/internal
  without internals; `503` dependency unavailable.

Example error envelope (P8):

```json
{
  "error": {
    "code": "CAPABILITY_SHORTAGE",
    "message": "Draft requires 5 shafts; profile allows 4.",
    "stage": "draft",
    "details": {"required_shafts": 5, "available_shafts": 4},
    "findings": [
      {
        "rule_id": "DRAFT_CAPABILITY_SHAFTS",
        "severity": "error",
        "message": "Draft requires 5 shaft(s); profile supports at most 4.",
        "coordinates": null,
        "direction": null,
        "expected": ["2..4 shafts"],
        "actual": "5 shaft(s) required",
        "span": null,
        "suggestion": "..."
      }
    ],
    "correlation_id": "req_..."
  }
}
```

### 6.2 Implemented P8 endpoints (`/api/v1`)

The as-built API is a superset of the conceptual R1 workflow surface. The
normative workflow list in section 8 is retained for traceability; the
implemented endpoints are:

**Health and operations**

- `GET /health`, `GET /ready`, `GET /metrics` (plus unversioned aliases)
- `GET /operations/{operation_id}`, `GET /operations`

**Designs, versions and exports**

- `POST /designs` (`{name, idempotency_key?}`) → `201`
- `GET /designs` → `{designs, count, total}`
- `GET /designs/{id}` → design + latest `DesignRun` (`?version_id=` selects)
- `GET /designs/{id}/versions`
- `GET /designs/{id}/versions/{version_id}`, `GET /designs/{id}/runs/{version_id}`
- `POST /designs/{id}/requests` (`{prompt, idempotency_key?, async?}`) → synchronous
  `DesignRun`; `async=true` → `202` operation envelope
- `GET /designs/{id}/artifacts`
- `GET /designs/{id}/export?format=weave|json|zip|bundle|svg|png|csv|pdf`
  (`version_id?`, `include_events?`); `json`/`zip`/`bundle` are the ZIP JSON
  bundle; `pdf` returns `422 EXPORT_FORMAT_UNSUPPORTED` (deferred `Should`)
- `GET /artifacts/{hash}` — verified immutable bytes

**Manual/fallback stages** (each persists artifacts): `POST /nlp/interpret`,
`/dsl/generate`, `/compiler/compile`, `/patterns/generate`, `/validate`,
`/drafts/generate`.

**Simulations**

- `POST /simulations` (`{draft|draft_hash|draft_id|artifact_hash, options?,
  auto_run?, simulation_id?, idempotency_key?}`) → `201`
- `GET /simulations`, `GET /simulations/{id}`
- `POST /simulations/{id}/commands` (`{command|action, max_picks?,
  idempotency_key?}`); commands `run`, `step`, `step_phase`, `pause`, `resume`,
  `reset`, `fast_forward`, `stop`, `start`
- `GET /simulations/{id}/state`
- `GET /simulations/{id}/events?after=N&limit=M`
- `WS /simulations/{id}/events` (`?after_sequence=N` or subscribe message)

### 6.3 WebSocket contract

One channel per simulation run: `/api/v1/simulations/{id}/events`. On subscribe
the server first sends a `snapshot` with `LoomState`, sequence number and
optional final matrix hash, then ordered `event` messages with monotonic
`sequence_number`. Events use the SRS envelope (`simulation_id`,
`sequence_number`, `timestamp`, `event_type`, `pick_index`, `phase`,
`state_snapshot_ref`, `payload`); timestamps are informational and logical replay
uses sequence/commands. The client applies events in order, ignores duplicates
and stale snapshots, and reconnects with `after_sequence`; the server replays
retained events or sends a fresh snapshot. Ping/pong heartbeat is supported with
configurable interval and optional idle close. Close codes: **4400** bad
message/subscribe, **4404** not found, **4408** idle timeout, **1011** internal.
Event payloads are bounded (8,192 canonical bytes in P5); large snapshots are
artifact references.

## 7. Deployment topology and technology stack

```text
[Browser]
   | HTTPS / localhost
[Reverse proxy or dev server]
   |-- static web app
   |-- /api, /ws --> [FastAPI service, one worker for R1]
                        |-- PostgreSQL (SQLite local fallback)
                        |-- artifact volume (filesystem / S3 seam)
                        |-- inference adapter --> [local inference worker]
```

- Docker Compose (local/demo) defines `postgres`, `api`, `web`; **not executed**
  in the reference environment because Docker was unavailable.
- API runs one worker for R1 because simulation sessions and rate limits are
  in-process (D-13). Multiple workers require a DB-backed session/worker model
  and shared rate limits; never silently share in-memory sessions.
- Inference runs as a separate local process/container behind the adapter;
  deterministic stages run without it. R1 uses no hosted inference at request
  time (D-17).
- No GPU is required for compiler/pattern/validation/draft/simulation. Training
  is offline and outside the request-time path. Reference dev environment:
  Windows 11, i5-11320H, 8 GB RAM, GTX 1650 4 GB, CUDA 12.1; deterministic core
  on CPU; small-model inference uses GPU when available with GGUF/CPU fallback.
- Cloud training (D-20, amended 2026-12-24) is optional and **synthetic-only**:
  Colab GPU tooling/fallback plus Kaggle Notebooks T4×2 (about 30 GPU-h/week,
  12-hour sessions) for curriculum/synthetic runs. Guardrails: never upload
  human-authored held-out prompts, human-reviewed seeds, private/user data,
  secrets, API keys or Kaggle/OAuth tokens; private datasets/kernels with
  manifest/hash verification; human-authored held-out evaluation stays
  local/controlled; LoRA/QLoRA only; no full fine-tune/from-scratch; 7B+ needs a
  separate owner decision; D-09 thresholds unchanged.
- Model weights, adapters, datasets and generated artifacts live outside the
  repository (ignored/gitignored); only configs, manifests and reports are
  committed. Secrets come from environment/secret store only.

| Layer | Choice | Status / notes |
|---|---|---|
| Backend language | Python 3.12 | SRS-specified |
| API framework | FastAPI + Pydantic v2 | SRS / implementation |
| Parser | Lark 1.3.1 (LALR(1), zero conflicts) | SRS-acceptable; frozen grammar |
| Numeric | NumPy | Vectorised pattern/validation work |
| ORM/migrations | SQLAlchemy 2 + Alembic (psycopg v3 driver) | PostgreSQL-compatible schema; SQLite tested fallback |
| Database | PostgreSQL | R1 target; runtime not executed locally |
| Artifact storage | Filesystem adapter (`sha256/xx/yy/<digest>`), S3 seam | Replaceable |
| Frontend | TypeScript + React 19 + Vite 6 | Implemented P7 workspace |
| 2D rendering | Canvas 2D with accessible table alternative | 256×256 responsive |
| 3D rendering | Three.js + React Three Fiber/Drei | Simplified loom; lazy-loaded; fallback |
| Client motion/UI | GSAP/ScrollTrigger, Motion, Lenis (landing only), Radix, Lucide | Respects reduced motion |
| Testing | pytest, Hypothesis, Playwright, Vitest | See [05](05-evaluation-and-testing.md) |
| ML | PyTorch, HF Transformers, PEFT/LoRA, Datasets; QLoRA 4-bit | Offline training; local adapter seam |
| Creative layer | `packages/design` (`weave-design`) | Motifs, lowering, preview, DesignSession (D-18/D-19) |
| Packaging | uv/pyproject, pnpm, Docker Compose | Compose not executed locally |
| CI | GitHub Actions or equivalent | Lint, typecheck, tests, build |

## 8. Workflows

### 8.1 Stage-gated end-to-end pipeline

```text
Prompt → normalize/interpret → clarification/assumptions? → DesignSpec
 → generate DSL → parse/AST → semantic analysis → canonical WeaveIR
 → pattern generation → pattern validation
 → draft generation → draft + loom validation
 → simulation → final topology check → 2D/3D views + exports
```

Each stage consumes the previous validated artifact, writes its own immutable
artifact, and returns explicit success/failure/inconclusive. No stage silently
repairs an upstream artifact; model-DSL repair (when enabled) is bounded and
explicit with provenance.

| Stage | Input | Output | Failure mode |
|---|---|---|---|
| Interpret | Prompt, vocabulary, schema | DesignSpec + assumptions/clarifications | `NLP_*` error or clarification request |
| Generate DSL | Validated DesignSpec | DSL source + metadata | `DSL_GENERATION_*`, bounded repair |
| Parse | DSL source | AST + syntax diagnostics | `DSL_SYNTAX_*` |
| Semantic | AST + registries | Semantic model + diagnostics | `DSL_SEMANTIC_*`, `DSL_CONFLICT_*` |
| Compile | Semantic model | WeaveIR + hash | `COMPILER_*` |
| Pattern | IR + registry | PatternArtifact | `PATTERN_*` |
| Pattern validation | IR + pattern + constraints | ValidationReport | `invalid`/`inconclusive` |
| Draft | Pattern + LoomProfile | DraftArtifact | `DRAFT_*`, `CAPABILITY_*` |
| Draft validation | Pattern + draft + profile | ValidationReport | `invalid`/`capability` |
| Simulate | Draft + profile + options | SimulationRun, events, final matrix | `SIM_*`, faulted state |
| Final check | Simulated matrix + expected | ValidationReport | `SIM_MISMATCH` |
| Render/export | Accepted artifacts | Views/files | `RENDER_*`/`EXPORT_*` |

### 8.2 Natural-language interpretation

1. Normalise prompt (whitespace, Unicode, length limit; default 4,000 chars).
2. Extract textile terminology/intent/slots into a candidate DesignSpec.
3. Validate against the DesignSpec schema; reject invalid output.
4. Detect missing required fields, ambiguity, conflicts. Do not invent repeat
   sizes or features without a documented default.
5. Mark every value `explicit`, `inferred` or `defaulted` with rationale.
6. Return a validated DesignSpec or structured clarifications. User-approved
   assumptions are recorded in provenance before compilation.
7. Only then generate DSL. The deterministic emitter is the guaranteed path;
   model-authored DSL (when enabled) passes the same parser/semantic/capability
   gates.

The two-stage model contract permits extraction and DSL generation in one or
two calls, but each result independently passes schema + semantic validation.
Bounded repair allows at most 1–2 attempts (default 1, max 3) with diagnostics
and then controlled failure; it never loops indefinitely or bypasses the parser.

### 8.3 Compilation, pattern and validation

Compilation is `source → tokens → AST → semantic model → IR`. Parse errors stop
before semantic analysis (v1.0 parser reports the first syntax error); semantic
errors stop before IR creation; warning-only programs may compile. IR is
immutable and content-addressed; generated matrices are not part of it (D-04).
Compile failure never creates a draft or simulation.

Pattern generation resolves a generator, validates parameters/repeat (rejecting
instead of resizing), generates the base matrix, applies ordered transforms,
computes repeat metadata and provenance, persists the artifact, then runs
pattern-scope validation. Invalid patterns return findings with coordinates; no
draft or simulation is produced. Correction is deferred in R1 (D-15).

### 8.4 Draft workflow

1. Resolve the loom profile (explicit or deterministic auto-selection).
2. Validate pattern/profile compatibility.
3. Group warp ends by column signature; assign shafts deterministically.
4. Derive the lift plan for every pick.
5. Derive tie-up/treadling from distinct lift sets when requested/supported.
6. Build the hash-linked DraftArtifact with provenance.
7. Reconstruct the matrix from threading + lift plan (or tie-up/treadling) and
   compare cell-by-cell with the source.
8. Check shaft/treadle/heddle/reed/max-pick limits.
9. Any mismatch or capability failure blocks simulation.

### 8.5 Simulation lifecycle

`POST /api/v1/simulations` accepts a draft reference plus options (and an
optional `auto_run`). The server verifies draft hash, profile version and prior
validation state; the run is bound to exact draft/profile versions and returns a
simulation ID, initial `LoomState` and event-stream endpoint.

Per pick, six ordered logical operations run (D-13). The first two both occur in
the persisted phase `SHEDDING`:

| # | Operation | LoomState.phase | Precondition | Postcondition |
|---|---|---|---|---|
| 1 | `SELECT_SHED` | `SHEDDING` | Next pick exists; not paused/faulted | Lift set selected |
| 2 | `OPEN_SHED` | `SHEDDING` | Lift set selected | Shafts match lift set; shed formed |
| 3 | `INSERT_WEFT` | `WEFT_INSERTION` | Shed open | Pending weft recorded |
| 4 | `BEAT_UP` | `BEAT_UP` | Weft inserted | Whole pick row committed atomically |
| 5 | `TAKE_UP` | `TAKE_UP` | Pick committed | Fabric position / `fabric_length_picks` advances |
| 6 | `ADVANCE` | `SHEDDING` / `COMPLETED` | Take-up complete | Pick index increments or run completes |

Rules:

- Commit point is `BEAT_UP`; committed rows are written atomically and never
  partially. Illegal transitions before `BEAT_UP` emit a deterministic fault and
  preserve the last fully committed fabric state.
- Faults after `BEAT_UP` preserve the committed whole row but leave the pick
  cycle incomplete; recovery completes from persisted phase or marks the run
  interrupted, never rolling back committed rows or claiming completion.
- `fabric_length_picks` advances at `TAKE_UP` and may lag committed rows between
  beat-up and take-up. Completion requires the full committed matrix and a
  completed take-up/advance cycle.
- Fault state sets `LoomState.phase = FAULTED`, `execution_status = ERROR`, run
  `FAILED` (there is no separate `FAULTED` execution status).
- `weft_inserted` is a phase guard; the committed matrix is authoritative.
  `current_shed` is derived from shaft positions + threading, never stored as an
  independent contradictory list.
- `reset` returns to the initial state for the same draft/profile/options while
  retaining prior event history. `pause`/`resume` act at safe phase boundaries.
  `step` advances one complete pick (six operation events); `step_phase` is
  testing-only. `fast_forward` advances up to a configured bound with batched or
  coalesced events preserving logical order.
- Completion requires all picks committed and taken up, all postconditions, and
  final matrix equality with the draft-expected matrix. A mismatch fails the run
  with first-mismatch coordinates/count.
- Deterministic replay: same draft/profile/simulator version/options/initial
  state yields identical ordered logical transitions and final matrix.

P5 implementation details: schema versions and simulator version `0.1.0`;
`LoomState` adds internal `next_operation`/`selected_lift_set` for phase
stepping and validates persisted `current_shed` as derived. `SimulationEvent` IDs
are deterministic (`evt_` + hash prefix); payloads are bounded to 8,192 canonical
bytes; optional timestamps are excluded from identity/hashing. `step()` emits
six operation events from a pick boundary plus `snapshot` when the interval is
reached. Commands `start`, `pause`, `resume`, `stop`, `reset`, `fast_forward`
and faults emit corresponding event types. Valid commands in the wrong
status/phase emit a deterministic `fault` event with `phase=faulted`,
`execution_status=error`, run status `failed`, preserving committed rows.
Snapshots are created initially, every `snapshot_interval` completed picks
(default 50), and at reset/fault/completion; each validates state sequence,
committed rows and fabric hash. `events_after` returns sorted unique events
after a sequence; `get_snapshot(after_sequence)` returns the latest snapshot at
or before it; `reconnect` returns snapshot + retained events + deduplicated new
events. `SimulationSession.from_snapshot()` restores a snapshot and replays
suffix commands to identical logical hashes. `SimulatorOptions(max_picks=100,
snapshot_interval=50, fault_injection=None)` bounds a single fast-forward call;
fault injection kinds are `invalid_phase`, `missing_shaft`, `missing_treadle`,
`corrupt_ref`, `row_mismatch`, disabled by default and never mutating the draft.
`SimulationResult.verification` is an immutable `scope="simulation"` report
linked to `simulation_hash`; only completed, matching, valid results report
`ok = true`.

### 8.6 API and WebSocket synchronisation

The browser can send REST commands for `pause`/`resume`/`step`/`reset`/
`fast-forward`, but never optimistically advances authoritative state: it waits
for the command response/events. The backend is authoritative for phase, pick,
shaft positions and committed fabric. The frontend applies WebSocket events to
its local store; duplicate or out-of-order events are suppressed and stale
snapshots rejected. Animations interpolate between logical states and frame
timing cannot affect correctness. On reconnect the client sends
`after_sequence`; if retention has expired the server sends a fresh snapshot.
When WebGL is unavailable the 2D/text fallback remains fully functional, with
status conveyed by text/symbols as well as colour.

### 8.7 Export workflow

1. Resolve the accepted DesignBundle/version set (`version_id` or latest).
2. Verify artifact hashes and schema versions.
3. Export `.weave` source, JSON/ZIP bundle with manifest and artifact payloads,
   SVG/PNG 2D renderings, and CSV matrix where applicable. PDF is deferred and
   returns `422 EXPORT_FORMAT_UNSUPPORTED`.
4. Include provenance/version metadata but no secrets or unnecessary prompt
   content; event logs are excluded unless `include_events=true`.
5. Large bundles may use an operation ID. Export never re-runs the pipeline or
   silently substitutes a newer incompatible version.

### 8.8 Exceptional scenarios

| Scenario | Expected behaviour |
|---|---|
| Ambiguous request | Clarification request or explicit approved assumption; no silent invention |
| Unsupported weave | Explicit unsupported-capability list; no fabricated program |
| Excessive float | Validation invalid with exact run/coordinates; no draft/simulation |
| Repeat incompatible | Generator diagnostic; no silent resize |
| Matrix unrealizable on profile | Draft capability error with minimum required shafts/treadles |
| Draft mismatch | Block simulation; report mismatch coordinates |
| Illegal simulation command | Fault event; state unchanged; no partial pick commit |
| Model timeout/invalid JSON | Controlled error/bounded repair; existing design untouched |
| Artifact hash mismatch | Integrity error; refuse load/replay |
| WebSocket disconnect | Reconnect with `after_sequence`; snapshot fallback; no duplicate application |
| Browser without WebGL | 2D/text fallback; validation and status still inspectable |
| Restart mid-simulation | Reload persisted state/events or mark interrupted; never claim completion |

### 8.9 Acceptance mapping

| Workflow | Acceptance evidence |
|---|---|
| NL → DesignSpec | A1 evaluation report (deferred, not passed — D-22) |
| DSL → IR | A2 golden compile + diagnostics |
| IR → pattern | A3 golden matrices |
| Pattern validation | A4 positive/negative corpus |
| Draft | A5 reconstruction equality |
| Simulation | A6 completion/fault tests |
| Visualization | A7 sync/visual tests |
| Reload/export/reproduce | A8 + G9 |
| Performance/security | G10 |

## 9. Web application architecture (`apps/web`)

The web app is a React 19 + TypeScript + Vite workspace for inspecting the
deterministic pipeline and creative design previews. The frontend never owns
validation or simulation state: every displayed stage comes from backend
artifacts/responses or clearly labelled frozen sample fixtures in
`src/demo/data/`.

Routes (hash-based):

- `#/` — landing/overview with visual story and live end-to-end preview
- `#/about` — project rationale, honest limits and status
- `#/samples` — sample gallery and walkthrough; `#/demo` is an alias
- `#/demo/<key>` — frozen deterministic sample workspace (no backend needed)
- `#/studio` and `#/studio/<id>` — live deterministic Studio and saved design workspace backed by `/api/v1`
- `#/designs` — saved design shelf (local API store)
- Unknown routes render a friendly not-found page

Implemented workspace surfaces: plain-language brief composer with structure
presets and one-click examples; result-first Studio with Cloth / Draft / Details
tabs, conditional Checks on findings, a Brief drawer and a single outcome panel
for clarify/unsupported runs; specification summary with assumptions and
clarifications; 2D Canvas matrix with zoom/pan/fit, repeat-unit/expanded view,
coordinate selection, validation highlights and a keyboard/table alternative;
synchronised read-only draft panels (threading, tie-up, treadling, lift plan);
validation inspector; artifact/DSL/IR inspectors; labeled export menu with
keyboard navigation; simulation transport and WebSocket sync; lazy-loaded 3D
loom on a white studio stage with orbit controls and a non-WebGL SVG/text
fallback. The 3D scene is driven by state/event data and never drives
simulation; WebGL failure falls back without losing inspection capability.

Frontend interaction rules:

- Refs/state are local to views; authoritative artifacts live in the API. The
  persisted `DesignBundle` and `DesignRun` are reloaded on studio load.
- `StudioPage` reads an optional `prompt` query parameter from the hash
  (`#/studio?prompt=...`) to support deep links and structure presets.
- The interface follows the light "soft daylight notebook" direction: pale sky
  canvas, near-black CTAs, restrained borders/radii, generous display
  typography, and a bespoke soft-clay character cast themed around yarn, warp/weft,
  bobbins, shuttles, swatches and stitches. Motion (GSAP/ScrollTrigger on the
  landing page, Motion for layout/status, Lenis smooth scroll on landing only)
  respects `prefers-reduced-motion`.
- Accessibility: keyboard-operable controls, semantic regions, visible focus,
  text/symbol status alongside colour, reduced-motion support, and responsive
  layouts at desktop and mobile widths (no horizontal overflow).
- Commands: `pnpm --dir apps/web dev`, `build` (`tsc --noEmit && vite build`),
  `test` (Vitest), `test:e2e` (Playwright against live API + Vite). Vite proxies
  `/api` and WebSocket upgrades to `http://127.0.0.1:8000`.

Known frontend limits: R1 is inspection/view plus prompt submission; interactive
matrix/draft editing and correction are deferred. Browser FPS numbers depend on
host GPU and are recorded in [05](05-evaluation-and-testing.md). The production
build is large but passes; chunk-size warnings are tracked, not failures.

## 10. Observability, performance and scalability

- Structured JSON logs carry `correlation_id`, `design_id`, `stage`,
  `artifact_hash` and error code; logs never include raw secrets, headers, request
  bodies or full prompts by default.
- Metrics cover stage success/failure, validation category counts, model
  latency/error rate, draft capability failures, simulation duration/picks, and
  renderer FPS where measured. Health endpoints expose liveness/readiness;
  `/metrics` exposes counters.
- Backup/restore: PostgreSQL dump + artifact-store snapshot (or the P8 backup CLI
  ZIP containing `manifest.json`, `database.json` and `artifacts/<digest>`).
  Recovery tests verify artifact SHA-256 on restore, then reload a design and
  re-simulate to compare hashes.
- Event retention is configurable; snapshots permit replay beyond retention.
  Oversized work (matrix/repeat/transform/event bounds) is rejected with
  structured diagnostics; pattern/validation use NumPy vectorisation; draft
  grouping hashes bit-packed column signatures; simulation is CPU-light with
  batched events for accelerated mode; the 2D renderer culls off-viewport cells;
  the 3D scene uses simplified geometry/LOD and render-on-demand with target 60
  FPS and a 30 FPS degraded floor (D-12). Compiled artifacts may be cached by
  hash; cache keys include versions.

## 11. Security architecture

The detailed audit, privacy controls and residual risks are in
[07-security-and-privacy.md](07-security-and-privacy.md). Summary:

| Threat | Control |
|---|---|
| Malicious DSL / model output | No host-language execution; parser only builds AST; schema/semantic/capability checks; bounded sizes |
| Prompt injection / model misuse | Model has no tools/DB/filesystem/shell/simulator control; output is data; no secrets in prompts |
| Cloud training data leakage | D-20 guardrails: synthetic/curriculum only; never upload human data/secrets; private datasets/kernels; manifest/hash checks; credentials outside repo |
| Oversized payloads / DoS | Request/body/matrix/repeat/event limits; timeouts; in-memory rate limits; single worker |
| Artifact tampering | Content hashes verified on load; immutable store; DB/FK checks |
| Secret leakage | Environment/secret store; redact credentials and prompt content from logs |
| Unauthorized access | Default local/trusted deployment; public exposure requires auth, TLS, rate limits and privacy review (D-14) |
| SQL injection | Parameterised queries/ORM; least-privilege DB user |
| Dependency risk | Lockfiles, dependency audit, pinned model artifacts/checksums |

No authentication is assumed for the default R1 local demo. That is an explicit
deployment assumption, not a security claim. API binds to `127.0.0.1` by
default; CORS allows only localhost dev origins unless configured.

## 12. Key architectural risks and mitigations

| Risk | Architectural response |
|---|---|
| IR vs matrix ordering confusion | Immutable IR + separate PatternArtifact (D-04); orientation metadata required |
| Draft unrealizability | Exact column-signature grouping + capability errors (D-05); reconstruction gate |
| Model hallucination | Adapter + schema validation + deterministic DSL emitter (D-07); no tools |
| Creative intent silently lost | Structured `CapabilityLimitation` records and warnings for clipping, out-of-bounds panels, motif clipping and validation/draft/simulation failures (D-19) |
| Creative extension breaking hashes | Optional creative fields/declarations/section omitted when absent; golden regression for non-creative artifacts and P6 fixtures (D-18) |
| Creative underfitting / confounded model comparison | D-21 datasets/configs/ladder; synthetic-only diagnostics recorded in [05](05-evaluation-and-testing.md); SLM not selected; 3B paused at step-200 (D-22) |
| Design session vs simulator state confusion | Separate `DesignSession` and P5 simulator state machines; `DesignPreview` separate from loom 2D/3D views (D-19) |
| Simulation state loss | Event-sourced run + snapshots + last-committed-state rule; single-worker R1 |
| 3D performance | Simplified geometry, textured fabric, LOD, render-on-demand, 2D fallback (D-12) |
| Textile convention errors | Decision register + golden corpus + provisional status pending DR-01..DR-10 (deferred, D-22) |
| Scope creep | R1 boundary in requirements; `Should`/`Future` excluded from gates |

## 13. Repository structure

```text
weave/
  apps/
    api/                 # FastAPI app, routes, orchestration, persistence, exports
    web/                 # React/TS frontend (landing, demo, studio, designs)
  packages/
    domain/              # units, colours, matrix, yarn, errors, IDs
    dsl/                 # grammar, lexer/parser, ast, semantic
    compiler/            # IR, lowering, canonicalisation
    patterns/            # generators, transforms, metrics, registry
    validation/          # rules, automata, reports
    drafts/              # threading, tie-up, treadling, loom mapping
    simulator/           # state machine, events, dobby, replay
    language/            # DesignSpec, deterministic emitter, contained gateway
    design/              # motifs, creative lowering, preview, DesignSession
    visualization/       # render specs shared with the frontend
  ml/
    data_generation/     # generators, manifests, validators
    training/            # LoRA/QLoRA configs, Colab/Kaggle tooling
    evaluation/          # harness, results
    inference/           # local HF adapter, diagnostic normalizers
  tests/                 # unit, golden, integration, end_to_end, performance, security
  docs/                  # canonical documentation (this file set)
  deploy/                # docker-compose.yml, migrations
  scripts/               # benchmark, docs checks, helpers
```

## 14. Decision, deferral and phase status

- All R1 decisions D-01..D-17 were confirmed on 2026-12-15; D-18..D-22 were
  recorded through 2026-12-24. See [03](03-implementation-review.md) for the full
  register.
- P0–P9 are Done for local release candidate `0.1.0` (tag `v0.1.0-rc1` after the
  P9 commit). P6 is Done as a phase with the deterministic language path
  authoritative; the SLM/front-end experiment is closed as synthetic diagnostic
  only and not selected; 3B training is paused at a synced step-200 checkpoint.
- A1 acceptance is **not claimed or passed**: human-reviewed seeds and
  human-authored held-out prompts remain 0; DR-01..DR-10 domain review is
  deferred (D-22). PostgreSQL and Docker Compose runtime were not executed
  locally (G9 limitation). Interactive editing and correction are deferred.
- The P7/P8 work preserved the deterministic core and API contracts while adding
  the workspace, 3D loom, persistence, exports, WebSocket simulation sync and
  operational baseline. No P7/P8 scope has been invented beyond the evidence in
  [08](08-release-and-demo.md).

## 15. Cross-document reconciliation notes

- **Endpoint list:** the conceptual R1 workflow surface (section 8) is narrower
  than the implemented P8 superset listed in section 6.2 (adds `GET /designs`,
  versions, operations, metrics, richer simulation bodies, `async=true`,
  `limit`, `step_phase`, `stop`, `start`).
- **Persistence schema:** `projects` in the architectural proposal corresponds to
  `designs` as built; `design_versions`, `operations`, `idempotency_keys` are P8
  additions.
- **Capability status code:** conceptual workflows allowed `422` or `409`; P8
  settled on `422` for capability/export semantic errors and `409` for state or
  idempotency conflicts.
- **Export formats:** CSV is implemented; PDF returns
  `422 EXPORT_FORMAT_UNSUPPORTED`.
- **Structure registry:** `rib` is deferred/not R1. Herringbone's D-11
  `block_width` is the DSL field `block`.
- **Error examples:** the architecture example uses `required`/`available` in
  `details`; P8 uses `required_shafts`/`available_shafts` with populated
  `findings`. Both use the same envelope keys; finding keys are `rule_id`,
  `severity`, `message`, `coordinates`, `direction`, `expected`, `actual`,
  `span`, `suggestion`.
- **Simulation request body:** conceptual `{draft_id, loom_profile_id, mode,
  options}` versus P8 `{draft|draft_hash|draft_id|artifact_hash, options?,
  auto_run?, simulation_id?, idempotency_key?}`.
- **Defaults:** P5 `snapshot_interval` defaults to 50 while workflow examples use
  20; `max_picks` defaults to 100 in `SimulatorOptions` yet the configured API
  bound is `WEAVE_MAX_FAST_FORWARD_PICKS=4096`.
- **Test counts:** Python suite is reported as 951 passed at the final snapshot;
  frontend build + 9 Vitest + 5 Playwright E2E are reported separately and not
  added to the Python total. The later frontend revamp added tests (see
  [05](05-evaluation-and-testing.md) for the current verification summary).
