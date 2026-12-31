# WEAVE upgrade task list

Constraint from the owner: keep the existing WEAVE design scheme (pale sky canvas, bone-white
panels, charcoal actions, iris-blue accent, soft clay art, current type stack and radii). Improve
structure, interaction, copy and clarity inside that scheme. Do not introduce a new visual identity.

## Status legend

- [ ] pending
- [~] in progress
- [x] done and checked

History note: entries 1-10 below log the first pass (2026-12-29). The
"v2 product upgrade (2026-12-30)" section records the current structure and
supersedes the earlier Samples/Studio layout details where they differ. Nothing is
committed yet.

## Tasks

- [x] Phase 1 audit: routes, components, copy, baseline Playwright captures at desktop and mobile.
- [x] Phase 2 planning: Studio information architecture, copy rules, consolidation plan, simulation
      interaction plan (this file + notes below).
- [x] 1. Brand assets: the supplied `logo.png` is cropped to `apps/web/public/brand/weave-lockup.png`,
      `weave-mark.png` and a transparent square `apps/web/public/favicon.png`. The lockup replaces
      the old SVG wordmark in the header and footer; the mark is the Studio thread avatar.
      Illustrations: the supplied `Cute Kawaii Yarn Weaving Icon Sheet.png` replaced the old inline
      clay art. All `src/components/clay/*` components now render the matching 1024x1024 sprites
      (served as WebP from `apps/web/public/illustrations/`), with the original placements, props
      and layout kept. `ClayLoom` (Loomi at the loom) is the new landing hero centerpiece;
      `ClayPuff` stays as the soft backdrop shape because the sheet has no equivalent.
- [x] 2. Design system and typography: kept the original tokens, palette and Geist family (Geist
      Mono for ids/hashes/code only). New Studio layout and controls use those same tokens. No new
      font families or palette were introduced.
- [x] 3. Copy overhaul: rewritten across landing, About, Samples, guide dialog, Studio shell,
      results panels, loom fallback, toasts and empty/error states. Plain, short, no em dashes, no
      internal schema jargon in primary copy. Test anchors kept where they document real behavior.
      v2 follow-up resolved the remaining British "colours" in fixture prompts and visible copy
      (US "colors" everywhere); internal schema keys and generated DSL source keep `colours`.
- [x] 4. Demo and Samples consolidation: `#/samples` and `#/demo` both render one Samples page with
      the sample cards, the guided walkthrough, the status legend, "What the set covers" notes and
      the live studio CTA. The duplicate Demo nav item and route were removed; `#/demo/<key>` and
      `#/studio?demo=1&key=<key>` workspaces are unchanged.
- [x] 5. Studio redesign inside the existing visual language:
      - start screen keeps the original studio hero, composer and guide;
      - workspace: 320px brief thread on the left with a pinned compact composer (live) or sample
        title/switcher and read-only note (samples), divider instead of stacked cards;
      - right workbench: plain title + status dot (no status pills), quiet export text links,
        four underline tabs (Cloth, Draft, Checks, Details);
      - Cloth tab: one large viewport with an underline switch `3D loom` (default) / `2D pattern` /
        `Preview`; controls strip underneath; selected cell details only after a cell is selected;
      - live refinements create the next version of the same design and stay in the brief thread;
      - Checks shows one calm line when clean and only reveals counts/filters/findings when there
        are findings; Draft keeps the four interactive grids and moves facts into a disclosure;
      - Details holds the full spec, files/hashes and the event log on demand;
      - footer hidden on workspace routes; responsive single-column stacking at <= 900px
        (samples: stage first, brief second; live: brief/composer first).
- [x] 6. 2D and 3D loom experience: both views read the same generated matrix, draft and simulation
      state. 3D loom is the default; 2D pattern is one switch away. Loom HUD reduced to a plain
      phase/pick/progress bar and quiet camera tools; 2D toolbar keeps zoom, fit, table toggle and
      the accessible table; sample trace has Play/Pause + slider. WebGL fallback and 256x256
      matrix performance tests still pass. No faked motion.
- [x] 7. Removed redundant AI-pattern chrome in the reworked Studio: status chips, version pills,
      7-step pipeline card, meta tag rows, stacked callout cards for normal runs, legend and hint
      paragraphs in the matrix, duplicated sim status grid and run-id code. Errors/clarifications
      still surface real alerts.
- [x] 8. Playwright verification (details below).
- [x] 9. Tests, build and docs (details below).
- [x] 10. Visual asset spritesheet for redesign handoff (logos excluded):
      `docs/assets/spritesheet/` contains `weave-spritesheet.png` (transparent, 3 x 7 cells at
      1024 px each with a 48 px gap and 48 px padding, 3264 x 7552 px), `weave-spritesheet-labeled.png`,
      21 individual transparent `sprites/<id>.png` files, `spritesheet.json` and a `README.md`
      mapping every sprite to its source component/props and where it appears. Every sprite is cut
      from the supplied icon sheet, centered inside an 840 x 840 px safe content box (92 px
      padding); optimized WebP copies are served from `apps/web/public/illustrations/`. Brand logos
      (lockup, mark, favicon) are not in the sheet and stay in `apps/web/public/`. `ClayPuff`
      background drift stays an inline SVG shape because the sheet has no equivalent. Also not
      included: generated weave swatches, live 3D scene, Lucide UI icons, design previews/exports
      (explained in the README).

## v2 product upgrade (2026-12-30)

Plan: `docs/upgrade-plan-v2.md`. All five defaults were approved and implemented.

- [x] WS1 copy and metadata purge: plain, short, conversational copy with no em dashes; no
      backend/fixture/schema/endpoint/sample-meta talk in primary screens (technical depth stays in
      Details, About and docs); US "colors" in UI and prompts; neutral `DemoEntry` metadata; removed
      raw ids from walkthrough and Designs; removed dormant sample callout.
- [x] WS2 Samples rebuild: short hero "See how a brief becomes cloth.", 4x2 (4/2/1 responsive)
      cloth-swatch cards using real `preview_svg` on neutral bone trays, clay props on edge cards,
      cleaned "One brief, start to finish." walkthrough, single closing CTA; removed pills, legend,
      yellow banner, backend notes, gallery notes and "No preview produced".
- [x] WS3 Studio start and one-click: single-column start, no StartGuide/server notes, instant
      example tiles (collapsed disclosures on mobile), `#/studio?prompt=...&start=1` auto-start with
      ref guard and stripped `start` query, retryable inline error that stays on start, prompt
      prefill without `start=1`, both landing structure sections use one-click links.
- [x] WS4 workspace: result-first shell, `BriefDrawer`, primary tabs Cloth / Draft / Details,
      conditional Checks auto-selected on failures, single `OutcomePanel` for clarify/unsupported,
      `runOutcome` classifier, `designDisplayName`, contextual transport only under Cloth + 3D loom,
      labeled keyboard-accessible Export menu with clean toasts, stage-first mobile for live and
      samples, no raw pipeline/limits noise when findings explain failure.
- [x] WS5 supporting screens: Designs in primary/mobile nav with human names and local-computer
      copy with no API/backend text; guide rewritten to 5 help tiles; landing, About, FAQ, footer and
      404 aligned; both `StartSpec` and `StructureArc` kept with unified behavior/copy.
- [x] WS6 cleanup, tests and verification: removed dead start-guide/sidebar CSS and `display:none`
      overrides; added `runOutcome.test.ts`, `designDisplayName.test.ts`, `demoMeta.test.ts`; updated
      `workspaceUtils.test.ts`; rewrote `e2e/smoke.spec.ts` (10 tests) and updated `e2e/perf.spec.ts`;
      removed temporary audit scripts.

## 3D loom rebuild follow-up (2026-12-30)

- [x] Rebuilt `Loom3DScene.tsx` as a detailed warm wooden studio floor loom: posts/A-frame braces and
      feet, top/side beams, handwheel and cloth crank, wound warp beam, hanging heddle frames with
      cords/heddles, dense instanced warp ends, slatted beater/reed, treadles, woven cloth ribbon,
      growing cloth roll, boat shuttle with weft thread, and a baked studio floor with contact/cast
      shadow. Removed `FloatingAccents`.
- [x] Kept real simulation wiring: shaft lift, pick progress, committed cloth rows and preview colors
      from simulation state/events/matrix, cloth roll growth, beater swing on `beat_up`, active
      treadle from `draft.treadling`/tie-up (new `treadleCount`/`activeTreadle` in `loomModel.ts`),
      and shuttle travel during `weft_insertion` with rest on the cloth.
- [x] Dark studio stage inside `.loom-canvas-host` radial gradient behind the transparent WebGL
      canvas; bone `loom-bar`/`loom-toolbar` chrome and light loading/hint treatment updated for the
      dark stage. Existing soft daylight app shell unchanged.
- [x] Landmark-based camera fit (`FRAMING_POINTS`, `fitPreset`, `PRESET_DIRECTIONS`) with recentering;
      default direction `(0.38, 0.3, 0.87)`, FOV 34, margins 0.91/0.86; Front/Top/Side fit and refit
      on resize until manual orbit; whole loom framed at desktop and mobile, cloth/shuttle clear of
      the near post.
- [x] Performance/accessibility: demand frameloop + IntersectionObserver pause, software-renderer
      LOD (dpr 0.75, no antialias, smaller textures, fewer ends/segments), full disposal, and
      reduced-motion snapping with damping/transitions disabled. `LoomFallback`, `#loom`, `loom-view`
      and `loom-canvas-host` preserved.
- [x] Fixed live reset sync discovered during loom checks: reset responses with `status: "created"`
      and `matches: false` no longer show a failed cloth; `simulation.ts` only trusts matches on
      terminal runs and clears result fields on reset, `StudioPage` stops falling back to stale
      `activeRun` matches/final matrix, `buildLoomModel` only fails on terminal mismatches, and two
      reducer tests were added.
- [x] Deleted all temporary `v2-loom-*.mjs` scripts and updated docs.

## Audit fixes and loom relight follow-up (2026-12-31)

Source of issues: `docs/audit-2026-12-31.md` (audit artifacts left untouched in the working tree,
not committed). No new visual identity or palette was introduced.

- [x] AUD-01 route reset: live Studio submit now updates the hash route through the router with
      `replace`, so `#/studio` remounts the start screen and deep-link/direct hash navigation no
      longer stays on the old workspace.
- [x] AUD-02/03/05 transport: added shared `transportCapabilities()` matching the backend
      allowlist; Replay sequences `reset` then `run` using a synchronous busy guard; Step, Forward
      and Stop are disabled in terminal states; Pause/Resume only appear when the authoritative
      status supports them; command refusals use plain copy; pick copy shows `Pick 0 / N` after
      reset; the More menu flips above its trigger near the viewport edge (desktop and mobile).
- [x] AUD-04 drawer layering: brief drawer overlay/content raised above the sticky header
      (z-index 80/81), close button and heading verified clickable at 1280x900 and 390x844.
- [x] AUD-06 exports: live JSON, SVG and PNG downloads now use the loaded run on the client (raw
      JSON record, colored `preview_svg`, colored PNG from preview cells), matching the demo
      exports and the menu labels; `.weave` remains the backend exact-source export.
- [x] AUD-07/08 naming: added `weave_api/naming.py`; auto-managed design names persist on each run,
      curated names stay untouched, and legacy rows get a derived `display_name` on read. The
      frontend `designDisplayName` mirrors the same product + structure rules and never returns
      raw prompts or structure-only fragments. Studio titles, breadcrumbs and Designs use the
      shared name; edits update the shelf row.
- [x] AUD-09 symmetry findings: the constraint conflict and symmetry rule mismatch with the same
      coordinates merge into one user-facing finding (combined message, both rule IDs, preserved
      evidence and coordinates). Checks auto-selection and the smoke assertions still pass.
- [x] AUD-10 drawer attribution: live receipts no longer repeat `WEAVE` as a meta tag; samples keep
      `Sample`.
- [x] AUD-11 Details density: spec section uses one heading and a distinct short lede; repeated
      validation artifacts are labelled `Pattern validation`, `Draft validation` and
      `Simulation validation`.
- [x] AUD-12 manual fallback: visible textarea label wired to the input, description link, and
      plain JSON error copy with optional line/column detail.
- [x] AUD-13 WebGL fallback: single-column stage-first layout, one calm neutral note, no yellow
      banner, no duplicate cloth/shaft block, toolbar label `2D loom` and no camera-controls
      explanation.
- [x] AUD-14 2D pattern: canvas plot field shares the white studio surface, grid fits with 12 px
      padding, larger gutters and readable axis labels (`Picks ↓`, `Ends →`, numbers); zoom, pan,
      selection and table behavior unchanged.
- [x] AUD-15/17 copy: landing, FAQ, About, footer and 404 no longer mention API keys, databases,
      backend stack names, `local engine` or `guided demo`; 404 links to overview, Samples and
      Studio.
- [x] AUD-16 export menu: roving tabindex and full Arrow/Home/End/Escape handling; keyboard
      activation focuses the first item, while pointer opening keeps focus on the toggle so the
      existing smoke ArrowDown sequence still works.
- [x] Loom relight and sharpening: white studio floor pool and lighter baked shadow, white studio
      lighting rig (hemisphere, ambient, warm key and cool rim; exposure 1.04), full-detail
      software textures/anisotropy and native CSS-resolution software DPR (1.0), hardware keeps
      MSAA and higher DPR range. White stage tokens updated in `loom.css` and `Loom3DScene.tsx`.
- [x] Regression tests and verification: added `e2e/audit-fixes.spec.ts` (9 tests), naming tests in
      `tests/api/test_naming.py`, transport capability tests and invalid-finding merge coverage.
      Final run: `tsc --noEmit` passed; Vitest 7 files / 46 tests; API pytest 58 tests; Vite build
      passed; Playwright smoke 10/10, audit fixes 9/9, perf 2/2 (NFR-PERF-06 zoom 21.2 ms / fit
      38.6 ms; NFR-PERF-07 60.27 fps on SwiftShader, canvas 1238x459); `scripts/check_docs.py`
      passed. Screenshot check covered 2D pattern desktop/mobile, WebGL fallback desktop/mobile
      and the mobile More menu.
- [x] Notes: legacy designs with identical product + structure still share a display name (for
      example many `Placemat · Plain weave` rows); legacy rows are normalized on read without a
      database migration. The 3D loom was only benchmarked/screenshotted on SwiftShader, not a
      physical GPU.

## Studio plan (summary)

- Start (no run): original centered studio start with composer and "What happens next" guide.
- Workspace (run exists):
  - Left: brief thread (user briefs and WEAVE receipts), pinned live composer or sample actions.
  - Right: run header, alerts only when needed, tabs Cloth / Draft / Checks / Details.
  - Cloth tab: one viewport, `3D loom` by default, switchable to `2D pattern` or `Preview`;
    controls strip beneath; cell inspector only on selection.
  - Draft, Checks, Details reuse the existing panels with reduced chrome and disclosures.
- Responsive: two columns above 900px, single document flow below. The site footer is hidden on
  workspace routes.

## Verification log

Environment: Windows, Vite dev server at 127.0.0.1:5173 and local uvicorn API at 127.0.0.1:8000.

- TypeScript `pnpm --dir apps/web exec tsc --noEmit`: passed.
- Frontend build `pnpm --dir apps/web build`: passed (Vite warning about large chunks, existing).
- Vitest `pnpm --dir apps/web test`: 4 files, 17 tests passed.
- Playwright `pnpm --dir apps/web exec playwright test` (workers set to 1 so the SwiftShader 3D
  FPS check is not disturbed by a parallel browser process): 7 passed.
  - NFR-PERF-06: 256x256 matrix submit + switch to 2D, zoom/fit frames 30.8 ms / 53.1 ms (< 250 ms).
  - NFR-PERF-07: default 3D loom WebGL, 31.2 fps on SwiftShader (>= 30 fps floor).
  - Live submit test, sample fallback test, samples gallery, unified guided walkthrough, landing /
    About / How-it-works navigation passed.
- Manual Playwright audit script (52 route/viewport checks: 13 routes x 4 viewports
  desktop 1440x900, laptop 1280x800, tablet 820x1100, mobile 390x844): 0 failures.
  Checked: horizontal overflow, presence of h1, unlabelled buttons/links, console errors,
  page errors, failed requests, footer visibility in workspaces.
- Interaction checks passed: guide dialog open/Escape close; sample view switch; matrix cell
  click selects and shows cell inspector; preview view; trace scrub + Play advances recorded
  events (0/48 -> 2/48 in 1.5 s); Draft / Checks / Details tabs; reload persistence; sample
  switcher; invalid sample opens Checks with 2 findings; clarify and unsupported alerts render;
  live submit creates a design and updates the URL; a refinement keeps the thread and adds a
  second request + receipt (4 messages); export `.weave` href points to the live API; browser
  back from a sample workspace returns to Samples.
- `python scripts/check_docs.py`: passed.
- New illustration sheet integration (2026-12-29):
  - All 21 sprites cut from the supplied sheet and wired into `apps/web/src/components/clay/`;
    contract check passed (21 unique docs PNGs + 21 site WebPs, each 1024x1024 with alpha, content
    inside the 840x840 safe box, transparent sheet 3264x7552).
  - `tsc --noEmit`, Vitest (4 files, 17 tests) and Vite build passed.
  - Playwright 7/7 passed on the final run (FPS 34.9 on SwiftShader; three earlier reruns dipped
    to 24.8-29.6 FPS while other apps on the host were busy, with no illustration requests on the
    workspace route).
  - Route audit 52/52 passed (0 console errors, 0 overflow) and art screenshot pass found no
    broken images or console errors on landing (desktop/mobile), About, Samples, Saved designs,
    404 and the guide dialog.
- v2 upgrade verification (2026-12-30, final counts include the loom follow-up):
  - `pnpm exec tsc --noEmit`: passed.
  - `pnpm exec vitest run`: 7 files, 42 tests passed.
  - `pnpm exec vite build`: passed.
  - `pnpm exec playwright test e2e/smoke.spec.ts`: 10/10 passed (landing one-click swatches, Samples,
    edge outcomes, live submit/workspace/export/Designs, instant Studio examples + Edit brief drawer,
    prefill without start, auto-start failure + Retry, mobile start/stage-first, non-WebGL fallback).
  - `pnpm exec playwright test e2e/perf.spec.ts`: 2/2 passed on final run after the loom rebuild.
    NFR-PERF-06: 256x256 e2e 6.51 s, zoom 38.5 ms, fit 42.2 ms. NFR-PERF-07: 60.05 fps on
    SwiftShader (floor 30) via the software-renderer LOD path; earlier pre-rebuild runs were
    31-35 fps solo with 28.3 fps under host load.
  - Audit 88 checks at 1440x900, 1280x800, 820x1100, 390x844: 0 console/page errors, 0 horizontal
    overflow, 0 banned words in primary copy. Samples 2807 px tall at 1440 (<= 3000, down from
    4795), columns 4/4/2/1. Invalid opens Checks with both findings, hides raw error/export bar;
    clarify/unsupported show only the outcome panel; clean run has 3 tabs; export menu fits and
    shows 4 labeled formats; drawer fits desktop and is full-screen at 390; live auto-start URL is
    `#/studio/<id>`, title "Scarf · 2/2 twill", status "All checks passed", mobile stage-first
    (`loomTop` 330); landing 5 + 9 swatches all end in `start=1`.
  - Only remaining on-screen `colours` is the literal DSL keyword in the generated source JSON on
    Details (authentic artifact source, not UI copy). Visible prompts use "colors".
  - Start fit at 390x844: heading, textarea (bottom 413) and submit (bottom 534) visible without
    scrolling; page height is 844 (fills viewport via layout min-height, not under 760).
  - Keyboard/contrast: visible 2px iris focus outline on Samples cards, reduced motion ~0, tabs
    ArrowRight works, export menu arrows/Home/End/Escape + focus return work, drawer traps Tab and
    returns focus to trigger; contrast ratios 19.46 / 5.01 / 10.15 / 17.57 / 5.13 (pass AA).
  - `python scripts/check_docs.py`: passed after updates.
  - Not fixture-covered: complete run with limits callout (`limitSummary` in `RunAlerts.tsx`).
- 3D loom rebuild verification (2026-12-30):
  - Screenshot pass at 1440x900 (default/front/top/side), 1280x900 and 390x844: all
    `data-renderer="webgl"`, 0 console/page errors; whole loom framed on desktop and mobile,
    cloth/shuttle visible and unobstructed by the near post; Front/Top/Side fit.
  - Trace scrubber states Shedding / Weft insertion / Beat-up / Take-up across picks 1-7 show shaft
    lift, beater swing, shuttle/weft thread and cloth roll growth; cushion/throw/placemat demos use
    their own preview colors; reduced-motion run at 1280x900 rendered WebGL with transition
    durations ~0 and instant scrubbed state (Weft insertion).
  - Live reset after sync fix: Reset -> Idle, "No picks committed yet · warp sheet only"; Step x4
    commits 1-4 of 16 picks with no error banner.
  - Final perf pass (workers 1, alone): NFR-PERF-06 e2e 6.51 s, zoom 38.5 ms, fit 42.2 ms;
    NFR-PERF-07 60.05 fps on SwiftShader WebGL (canvas 928x344 at 1280x900, software LOD) over
    181 frames / 3.014 s; floor >= 30 fps.
  - `pnpm exec tsc --noEmit`, `pnpm exec vitest run` (7 files / 42 tests), `pnpm exec vite build`,
    Playwright smoke 10/10, Playwright perf 2/2 and `python scripts/check_docs.py` all passed.

## Known gaps / unfinished items

- Brief thread history across a full page reload shows the latest run only (the page loads
  `GET /designs/{id}` which returns one run). Earlier versions are stored server-side but there is
  no frontend history loader for them yet.
- Draft editing remains read-only by design (original product constraint).
- Details tab still shows the full normalized spec and artifact inspector from the original build;
  they are now on demand rather than in the default view.
- Legacy CSS for unused panels (sample bar, old pipeline, old HUD rules) is still present in
  `workspace.css` / `loom.css`; removing it is cleanup, not required for behavior.
- Automated accessibility checks cover structure, labels, keyboard interactions and focus. v2 added
  a manual contrast calculation; no screen-reader run has been done in either pass.
- `ClayPuff` (the soft background drift behind the hero, StartSpec and About hero) remains an
  inline SVG shape because the supplied icon sheet has no equivalent; all other clay illustrations
  are raster sprites from `apps/web/public/illustrations/` (documented in the spritesheet README).
- Some legacy palette props on the raster components fall back to the nearest available colour in
  the new sheet (for example `WovenKnotBuddy` mint -> iris, `YarnSpool` mint/solar -> peach,
  `WovenPuff` tone -> the single white/blue cloud); visible site placements use the supported
  variants.
- v2 notes: start-guide and studio sidebar CSS were removed, but other legacy CSS for unused
  panels remains elsewhere; the complete-run-with-limits callout is not exercised by a bundled
  fixture; internal data schema keys `colours`/`colour_repeat` and the generated DSL source keep
  the British keyword for compatibility; NFR-PERF-07 is host-sensitive on SwiftShader. Changes
  remain uncommitted and the API/Vite servers stay running.
- Loom follow-up notes: no physical GPU was available, so only the SwiftShader software LOD path was
  screenshotted and benchmarked (the hardware-quality path is code-reviewed and typechecked); the
  reference inspiration image was not in the repo or temp folders, so the rebuild interprets the
  written description rather than pixel-matching it; `Loom3DScene` is a large lazy chunk (~994 kB
  raw / 269 kB gzip); the 3D loom stays an illustrative view with the existing simplification caveat.
