# WEAVE upgrade plan v2

Status: implemented and verified 2026-12-30. All six workstreams are complete; changes
remain uncommitted for review.

Scope: simplify the whole user flow, with the Samples page, the Studio route to a
finished design, the Studio workspace, and the copy around them as the main targets.
Companion log for the earlier pass: `docs/upgrade-task-list.md`.

## Guardrails

- Keep the soft daylight studio scheme: pale sky canvas, bone/white panels, charcoal
  actions, iris blue accent, clay characters, Geist. No new visual identity or palette.
- Keep Studio minimal and real: 3D loom is the default view, switchable to 2D pattern
  and Preview. No faked motion or backend behavior. No new badges or pills.
- Keep the existing routes: `#/`, `#/studio`, `#/studio/<id>`, `#/samples`,
  `#/demo`, `#/demo/<key>`, `#/designs`, `#/about`. `#/samples` and `#/demo` stay
  consolidated.
- Copy: plain, short, conversational. No em dashes. No backend, fixture, hash, schema
  or endpoint talk in primary screens. Technical facts stay available in Details,
  About and docs.
- All work remains uncommitted until reviewed.

## 1. How this audit was done

- Walked the live app with the API and Vite server running, using Playwright at
  desktop (1440x900), laptop (1280x800) and mobile (390x844).
- Captured and inspected: landing, all landing sections, Studio start, submit,
  workspace Cloth / 3D loom / 2D pattern / Preview, Draft, Checks, Details, Samples
  top and full page, sample workspaces for scarf / clarify / invalid symmetry,
  Designs, About, guide dialog, 404, and mobile versions of start, workspace and
  Samples.
- Measured page heights, element positions, visible copy and states, then checked
  the relevant source: `GalleryPage.tsx`, `StudioPage.tsx`, `PromptComposer.tsx`,
  `RunAlerts.tsx`, `EndToEndDemo.tsx`, `demoMeta.ts`, `DesignsPage.tsx`,
  `AppShell.tsx`, `BriefMarquee.tsx`, `StartSpec.tsx`, `StructureArc.tsx`, styles,
  tests and fixture data.
- Zero console errors across the walk. The problems below are design, copy and
  state-handling problems, not crashes.

Measured evidence:

| Screen | Observation |
| --- | --- |
| Samples, desktop 1440x900 | Page is 4795 px tall (5.3 viewports). Hero 531, cards 1628, walkthrough 936, status legend 506, "What the set covers" 223, CTA 205. 19 backend/sample-meta occurrences in `main` text. |
| Studio start, desktop | Composer plus a 544 px "What happens next" rail, 7 example tiles, and two local-server notes. |
| Studio start, mobile 390x844 | Page is 1772 px tall. Submit button starts at y=1008; "What happens next" starts at y=1145. |
| Live workspace, mobile 390x844 | Brief sidebar comes first; cloth stage starts at y=581. Samples reorder stage first, live does not. |
| Sample workspace, desktop | Four tabs, three Cloth views, a scrubber, and a persistent 320 px sidebar with sample selector, repeated prompt, receipt, "Saved sample" note and CTA. |
| Laptop sample workspace 1280x800 | Sidebar content overflows the viewport height; "Saved sample" card is partly cut off. |
| Invalid symmetry sample | Shows raw pipeline text (`creative realization did not complete...`, `SESSION_REALIZATION_FAILED`) plus a second callout that starts "The result is usable. The server reported these limits", above the actual findings. |

## 2. Current flow map

```text
Landing
  |-- header "Open the studio" / hero "Open the studio"
  |     -> Studio start -> type a brief -> "Weave this design" -> Workspace (Cloth, 3D loom)
  |-- "Try a weave" example card -> fills the brief only -> "Weave this design" -> Workspace
  |-- structure swatch (StartSpec or StructureArc) -> Studio prefilled -> "Weave this design" -> Workspace
  |-- "See a live end-to-end example" -> Samples
  |-- "How it works" -> embedded six-step walkthrough (same component as Samples)
  |-- "Saved results" marquee -> sample cards
  |
Samples (#/samples or #/demo)
  |-- hero -> yellow sample-data banner -> eight sample cards
  |-- guided walkthrough (six tabs, "Previous / Next")
  |-- status legend -> "What the set covers" -> studio CTA
  |-- card -> Sample workspace (#/demo/<key>)
         |-- sidebar: sample picker, prompt bubble, receipt, "Saved sample" note, "Weave your own"
         |-- stage: Cloth / Draft / Checks / Details; Cloth: 3D loom / 2D pattern / Preview
  |
Designs (only reachable from Studio start, sidebar, or footer, or #/designs)
  |-- prompt-like names + raw design id + updated time -> Workspace
```

Click cost today:

| Path | Today | Target |
| --- | --- | --- |
| Landing -> own brief -> design | Open studio, type, Weave (2 clicks + typing) | Same (2 clicks + typing) |
| Landing -> example brief -> design | Open studio, click example (fills only), click Weave (3 clicks) | Open studio, click example (2 clicks) |
| Landing structure swatch -> design | Click swatch (fills only), click Weave (2 clicks) | Click swatch (1 click) |
| Studio start -> example design | Click example, click Weave (2 clicks) | Click example (1 click) |
| Samples -> sample workspace | 2 clicks | 2 clicks |
| Sample with failing checks -> see findings | Open card, then find and click Checks (extra click, empty Cloth shown first) | Open card, Checks is already open |
| Any page -> Saved designs | Nav has no entry; find link in Studio, start rail or footer | Designs in primary nav |

## 3. Findings

Severity: P0 blocks the "simple and clear" goal; P1 is important polish or clarity;
P2 is cleanup.

### F1 (P0) Backend and sample-meta talk dominates the product

- Samples hero says "no backend" and "always labelled as samples"; meta line reads
  "Bundled sample files · no backend needed"; a yellow banner says "Sample data, not
  live backend state" and mentions the local API; the walkthrough says "not a live
  backend"; `EndToEndDemo` repeats "Verified deterministic sample run · frozen
  fixture, not live backend state" and cites `dsg_demo_scarf`; the status legend and
  "What the set covers" repeat it again.
- Sample workspace says "Saved sample. This replays a recorded run bundled with the
  app."; export tooltips/toasts say "frozen sample", "not exported by the server",
  "rendered in your browser from the frozen preview cells".
- Landing `BriefMarquee` says "bundled with the app, not live results from a server".
- Guide dialog has a "Samples vs. live" tile and backend wording.
- Designs hero prints `GET /api/v1/designs` and error/empty states talk about
  `VITE_API_BASE`, local API, offline gallery and "frozen samples".
- `RunAlerts` still contains a dormant sample callout in the same style.

The honest local-first point is worth keeping once, plainly, in About, FAQ and the
footer. It should not be the frame of every sample screen.

### F2 (P0) Samples is far too long and repeats itself

The page says the same thing in the hero, banner, walkthrough header, banner inside
the walkthrough, status legend, three "What the set covers" notes and closing CTA.
Eight cards are followed by roughly 1900 px of explanation before the CTA. The
legend explains states that the cards already show, and the three note cards repeat
the card copy.

### F3 (P0) Status pills and "OK" chrome

- Every complete sample card has a green "✓ OK" pill in its top row, next to an index
  number and a kicker. Edge-case cards get "Failed", "Unsupported" or "Clarify"
  pills.
- A full "Reading sample statuses" section repeats the four pills in a legend.
- The guided walkthrough and landing sample marquee also use "OK", "Clarify" and
  "Unsupported" chips.

Remove all of them from Samples, the landing page and the guided walkthrough. State
is communicated by the sample title, a short description and the workspace itself.

### F4 (P0) Sample card previews clash with the rest of the site

- Each card puts a 148 px flat preview SVG on a saturated pastel wash (mint,
  lavender, powder blue, solar yellow, peach). Next to the clay art and pale sky
  palette the result reads as bright pixel blocks, not cloth.
- Three edge cards reuse the same large pastel box with a "!" or "×" mark, "No
  preview produced" and a sentence that repeats the card description.
- Card body repeats information: index, kicker (`Scarf · 2/2 twill · 8×8`), title,
  full quoted prompt, blurb, then "Open the sample" on every card.

### F5 (P0) Edge-case workspaces are broken as an experience

- Invalid symmetry sample shows a raw pipeline error card (`creative realization did
  not complete the draft/simulation pipeline`, `SESSION_REALIZATION_FAILED`, stage,
  finding count) and a second purple callout saying "The result is usable. The server
  reported these limits" with the validation code and duplicated finding text.
- It opens on Cloth with "No loom run yet", even though the useful content is
  Checks. The direct-load path never applies the auto-tab logic that submit uses.
- Clarify and unsupported samples still render Cloth / Draft / Checks / Details and
  an empty stage ("No loom run yet", "No recorded simulation for this sample"),
  with no clear primary next action.

### F6 (P0) Getting from Studio to a design takes too many steps

- Studio start has a large hero, a composer with five weave tiles and three edge
  tiles, a four-step "What happens next" rail, a char count, hint, two server
  notes, and extra links. Clicking a tile only copies text into the textarea.
- From the landing page, a structure card takes two clicks (swatch, then Weave) and
  an example takes three (Studio, tile, Weave).
- On mobile the start page is 1772 px tall; the submit button is below the first
  screen and the explanatory rail sits between the form and the rest of the page.
- The start lede and two separate notes mention the local server/browser split,
  which is implementation detail rather than help with the task.

### F7 (P1) The workspace has too many layers and repeats status

- A permanent 320 px left rail holds a prompt title, links, a prompt bubble, a
  "Pattern ready" receipt, a second copy of the composer and its own server note.
- The stage adds a large prompt-as-title, a "Ready · Live design" line, "Matrix, cell
  by cell.", Cloth / Draft / Checks / Details, a 3D / 2D / Preview switch, a HUD
  with "Completed" and "Pick 8/8", a footer line "Cloth complete · final matrix
  matches the draft", and a seven-button transport row. Success is stated four
  times before the user has done anything.
- The transport row (Run, Step, count, Forward, Pause, Reset, Stop) appears under
  2D pattern and Preview too, where it has no relation to the content.
- The title is a truncated prompt ("Design a scarf in 2/2 twill 8x8, colours navy
  and cr...") rather than a short object name.
- On mobile the live workspace puts the whole rail above the cloth stage; Sample
  workspaces already do the opposite, so the two modes disagree.
- Exports are four tiny text links (`.weave JSON SVG PNG`) at the top right with no
  visible "Export" label or format explanation.

### F8 (P1) Details, Checks and naming still expose implementation language

- The Details section headline is "The brief, normalized." with `schema 1.0` and a
  version hash beside it. The spec content is useful; the framing is developer copy.
- Checks is a permanent tab that is empty ("Every check passed.") for clean runs.
- Loose technical labels remain across primary screens: "frozen", "fixture",
  "trace", "recorded sample", "status", "field", "rule ID", "matrix keys",
  `dsg_...` ids and "colours" mixed with "colors".

### F9 (P1) Saved designs are hard to find and hard to scan

- Designs is not in the primary navigation.
- The hero copy exposes the API URL and says "load its latest run and artifacts".
- Rows show a truncated prompt, a raw `dsg_...` id and an updated timestamp. There
  is no short human title, no preview cue, and duplicates are hard to tell apart.

### F10 (P1) Landing and guide drift from the new Samples and Studio

- Hero secondary link says "See a live end-to-end example" but opens static samples.
- `BriefMarquee` cards repeat the Samples OK pills and backend note.
- StartSpec says each structure "opens the studio with that brief filled in, ready
  to edit before you weave"; it should start the weave in one click.
- The landing has two structure sections (five swatches in StartSpec, nine in
  StructureArc), both prefilling only.
- "How it works" embeds `EndToEndDemo`, so it carries the same backend banner and OK
  chips as Samples.
- FAQ and the local-runs section mention SQLite, Postgres, Docker, test-only model
  paths and rule IDs in the main marketing flow. About is the right home for depth.

## 4. Target flow

```text
Landing
  |-- "Open the studio" -> Studio start -> type -> Weave -> Workspace
  |-- example tile -> runs immediately -> Workspace
  |-- structure swatch -> runs immediately -> Workspace
  |
Studio start (one screen)
  |-- brief textarea + Weave
  |-- example tiles are actions, not fillers
  |-- quiet links: Browse samples / Saved designs
  |
Workspace (result first, brief on demand)
  |-- top bar: breadcrumb/sample switcher or "Edit brief" + Export menu
  |-- Cloth (default): 3D loom | 2D pattern | Preview; transport only in 3D loom
  |-- Draft
  |-- Details: What WEAVE understood + checks summary + files + technical details
  |-- Checks tab appears only with findings and opens by default on failure
  |-- clarify / unsupported: a single outcome panel, no empty tabs
  |-- Edit brief opens a drawer with brief history + composer (desktop and mobile)
  |
Samples
  |-- short hero -> 4-column cloth-swatch card grid (8 cards, no pills, no banner)
  |-- one cleaned guided walkthrough -> one closing CTA
  |
Designs
  |-- primary nav entry, human names, no raw ids or API references
```

## 5. Workstreams

### WS1. Copy and content purge (P0)

Goal: remove implementation and sample-data framing from every primary screen.

Files: `GalleryPage.tsx`, `EndToEndDemo.tsx`, `StudioPage.tsx`,
`PromptComposer.tsx`, `RunAlerts.tsx`, `SpecSummary.tsx`, `ExportBar.tsx`,
`DocumentMeta` helpers, `DesignsPage.tsx`, `AppShell.tsx` (guide + footer),
`BriefMarquee.tsx`, `StructureArc.tsx`, `StartSpec.tsx`, `Closing.tsx`, `Faq.tsx`,
`AboutPage.tsx`, `demoMeta.ts`, `structures.ts`, plus CSS for removed elements.

Banned in primary UI copy (heroes, cards, banners, tabs, alerts, toasts, guide):
`frozen`, `fixture`, `bundled`, `backend`, `local API`, `local server`, `server`
(when describing architecture), `endpoint`, `GET /api...`, `schema`, `version
hash`, `normalized` as a heading, `recorded trace`, `sample data`, `no backend
needed`, `live studio` as a label.

Allowed in `Details > Technical details`, About's technical section, docs and code:
actual schema version, hashes, artifact ids, event log, local storage details.

Core replacements:

| Current | New |
| --- | --- |
| "Real briefs, frozen for exploring." | "See how a brief becomes cloth." |
| Samples hero paragraph about eight runs, backend and labels | "Open a finished sample to explore its pattern, draft, loom and checks." |
| "Bundled sample files · no backend needed" | Delete |
| Yellow "Sample data, not live backend state..." banner | Delete |
| "Every value comes from the bundled sample, not a live backend." | "Follow the navy scarf from one sentence to checked cloth." |
| "Verified deterministic sample run · frozen fixture, not live backend state." | Delete the banner |
| "Reading sample statuses" + legend | Delete section |
| "What the set covers" + three notes | Delete section |
| "The live studio sends your brief to the local API..." | "Write your own brief and WEAVE checks it as it goes." |
| "Open the live studio" | "Open the studio" |
| "Designs saved by the local WEAVE API (`GET ...`)" | "Designs you make in the Studio stay on this computer. Open one to see its latest result." |
| "Explore frozen samples instead" | "Browse samples" |
| Studio start lede mentioning the local server | "Describe what you want to weave in plain words." |
| "Runs on your local server. Nothing is checked in your browser." | Delete |
| "The engine runs on your local server..." | Delete |
| "Saved sample. This replays a recorded run bundled with the app." | Delete |
| "The brief, normalized." | "What WEAVE understood." |
| "Matrix, cell by cell." | Delete; the view switch labels the panel |
| "See a live end-to-end example" | "Explore the samples" |
| "Explore the demo" | "Browse samples" |
| "Sample PNG downloaded. It was rendered ... frozen preview cells." | "PNG downloaded." (same pattern for SVG, JSON, .weave) |
| "Samples vs. live" guide tile | Delete; keep the other help tiles, rewritten without backend words |
| "You cannot edit the draft directly in this release..." | "Briefs are read and checked automatically. Use Cloth, Draft and Details to see how a result was made." |

Also standardize on one vocabulary and US spelling:

- "sample" for the eight built-in examples; "saved design" for user designs.
- "Studio" for the authoring area, never "live studio".
- "colors", not "colours", in UI and the sample/structure brief prompts.
- "checks" and "findings"; keep "loom", "draft", "threading", "tie-up",
  "treadling", "lift plan" because they are real domain terms.
- Drop raw `dsg_...` ids from walkthrough labels and Designs rows.

Copy rule check before sign-off: grep visible copy for the banned list, em dashes,
"colours", "live studio", "frozen", "backend" and "fixture" across all routes.

### WS2. Samples page rebuild (P0/P1)

Goal: a calm gallery that fits the clay and soft daylight site, with no pills, no
banners and no repeated explanation.

Page structure, in order:

1. Hero: existing pale sky panel and clay illustration group. Short heading and one
   sentence. Two actions: "Open the scarf sample" and "Walk through the steps".
   No meta line.
2. Sample grid: one uniform grid of eight cards. No banner above it.
3. Guided walkthrough: heading "One brief, start to finish." plus one short lede.
   Keep the six-step walkthrough mechanics, cleaned under WS1.
4. Closing CTA: "Ready to weave your own?" one sentence, one primary "Open the
   studio" button.

Remove: `sample-banner`, `gallery-view__meta`, `guided-legend`, `STATUS_LEGEND`,
`gallery-notes`, `gallery-notes__grid`, and their CSS. Remove the "Jump to the
walkthrough" button if the walkthrough heading fits in the hero without it; keep it
if the page still needs the shortcut.

New card design (`SampleCard` + small `SampleClothTile` component):

```text
+----------------------------------+
|  bone / warm-neutral tray        |
|     rounded cloth swatch         |  actual preview SVG, soft shadow,
|     with stitched edge           |  no full-bleed wash
+----------------------------------+
| Navy & cream twill scarf      -> |
| Scarf · 2/2 twill                |
| A checked twill scarf with ...   |
+----------------------------------+
```

- Grid: 4 columns at >=1200 px, 2 columns at 700-1199 px, 1 column below 700 px.
  Two rows of four on desktop. No section split is needed if the edge cards use
  clear titles and descriptions.
- Card surface: `var(--color-paper-white)` / bone surface, existing line token and
  radius, soft hover lift. No saturated mint/lavender/peach/solar/powder fields.
- Preview tray: warm neutral field derived from the existing bone/peach/solar
  neutrals at low strength, with a soft inner light. Each design uses its real yarn
  colors from `preview_svg`; that is where the color lives.
- Cloth swatch: actual `preview_svg` rendered as a rounded fabric-sample tile (about
  160-180 px), vector SVG so it stays crisp, thin stitched border, layered soft
  shadow, optional 1-degree alternating tilt. Do not generate replacement art or
  alter the weave pattern.
- Edge cards: same tray and quiet swatch-card silhouette, with one small clay prop
  (`YarnSpool`, `ThreadLoop` or a knot buddy) and a plain caption in the body. No
  `!`/`×` tile and no "No preview produced" headline. Titles:
  - "Needs clarification" -> "A vague brief asks for more"
  - "Invalid symmetry example" -> "A twill that fails symmetry"
  - "Unsupported waffle example" -> "Waffle weave, not supported yet"
  Descriptions say what happened in one short sentence: stops and asks which
  structure; symmetry checks fail and no pattern is made; waffle is outside the
  supported structures.
- Card text: title, one short meta line (`Scarf · 2/2 twill`), one 1-2 line
  description. Remove the index, kicker row, quoted prompt, repeated blurb and the
  separate "Open the sample" row. The whole card stays one link; a small arrow at
  the title row appears on hover/focus. Keep `data-testid="gallery-card-<key>"` and
  the `#/demo/<key>` hrefs.
- Loading: neutral bone shimmer, same 4:3 tray ratio, no layout shift.
- Edge workspace presentation is in WS4, so an edge card never lands on empty tabs.

`demoMeta.ts`: replace `kicker`, `badge`, `tone`, `wash` with a neutral shape, for
example `kind: "complete" | "needs-detail" | "unsupported" | "invalid"`, `meta` and
`summary`, plus optional `art` for edge cards. Keep `key`, `designId`, `name`,
`prompt`. No status label helper stays in `GalleryPage`.

`EndToEndDemo` cleanup:

- Delete the top sample banner.
- Delete all "OK", "Clarify", "Unsupported" chips inside the walkthrough.
- Remove raw ids and source/schema meta from primary copy; keep concrete data
  (values, rule explanations, coordinates) in plain labels.
- Expand "Try the vague brief" and "What if a structure is not supported?" without
  "sample run dsg_..." captions.
- Update ResultStep actions: "Open this sample" and "Start your own brief".
- Keep test ids used by smoke tests (`e2e-demo`, `e2e-tab-*`, `e2e-panel-*`,
  `e2e-next`, `e2e-prev`, `e2e-ambiguous-*`, `e2e-fail-*`).

Acceptance:

- Samples desktop height roughly halves (target <= 3000 px at 1440x900, down from
  4795 px).
- Zero occurrences of the banned words and zero `.chip`/StatusChip elements in
  Samples and the walkthrough.
- 8 cards in a 4x2 desktop grid, 2x4 tablet, 8x1 mobile; no horizontal overflow.
- All preview trays share one neutral system; no full-bleed pastel card washes.
- Every card remains keyboard reachable and points to its existing sample route.

### WS3. Studio start: one click to a design (P0)

Goal: make the shortest path from intent to a finished design one click, and make
the start screen fit comfortably on a phone.

Layout changes (`StudioPage` start branch, `PromptComposer`):

- Keep h1 "What shall we weave?" and the label "Your brief" as stable anchors.
- Keep one short lede: "Describe what you want to weave in plain words."
- Remove `StartGuide` and the two-column start grid. One focused column, max width
  about 760 px.
- Composer:
  - textarea, short hint ("Name the object, weave, repeat, colors, density and
    size. Missing details come back as a question."), primary "Weave this design"
    and quiet Clear.
  - remove the character counter and both server status notes.
  - "Try an example" tiles become instant actions. Clicking Scarf, Cushion, Throw,
    Apron or Placemat fills the brief and submits immediately. Edge examples do the
    same so users see a clarify or refusal result in one click.
  - On mobile, the example groups are in collapsed disclosures below the submit
    button; the textarea, submit and hint stay above the fold.
  - below the composer: quiet links "Browse samples" and "Saved designs".
- Auto-start from landing:
  - `studioPromptHref(prompt)` returns `#/studio?prompt=...&start=1`.
  - `StudioPage` reads `start=1`, fills the prompt and starts one run, then removes
    `start` from the URL. Guard against StrictMode double effects with a ref and a
    stable idempotency key. If the request fails, stay on the start screen with the
    brief filled in, show one inline error with Retry, and never auto-loop.
  - If a user clicks again while submitting, the disabled state prevents a second
    request.
- Structure cards on the landing page (`StartSpec`, `StructureArc`): update helper
  copy from "opens the studio with that brief filled in" to "starts a design from
  this structure". Verify all nine structure prompts resolve to a real run.
- Remove the local-server framing in the start lede and notes. If the API is
  genuinely unreachable, the error card should say what to do: "Could not reach the
  local WEAVE service. Start it and try again." with Retry.

Trade-off to confirm: auto-start creates a saved design each time a landing
structure or Studio example is clicked. That matches how a new design normally
behaves, and keeps the flow to one click. A later cleanup action on the Designs
page can handle duplicates.

Acceptance:

- Landing structure card -> finished workspace in 1 click.
- Studio start example -> finished workspace in 1 click.
- Start page has no "What happens next" rail and no server notes.
- At 390x844 the start page heading, textarea and "Weave this design" are visible
  without scrolling; page height is under roughly 760 px when disclosures are
  closed (down from 1772 px).
- Prompt query links still fill the composer when `start=1` is absent.
- Manual keyboard run: tab to textarea, type, submit; example tiles are real
  buttons with clear accessible names.

### WS4. Workspace: result first, brief on demand (P1, largest change)

Goal: let the cloth be the page. Remove the permanent chat rail and make secondary
tools appear only when they apply.

Structure (`StudioPage.tsx`, new `BriefDrawer` / `OutcomePanel` / `ExportMenu` /
`ChecksSummary` components, `RunAlerts.tsx`, `SimulationPanel.tsx`):

```text
Top row:
  Samples / Navy & cream twill scarf   [Sample picker v]        [Weave your own]
  or Studio / Scarf                    [Saved designs]          [New brief]
Run header:
  Scarf · 2/2 twill                    All checks passed        [Edit brief] [Export v]
Tabs:
  Cloth   Draft   Details                         (Checks 2 only when findings exist)
Cloth toolbar:
  [ 3D loom | 2D pattern | Preview ]
Stage:
  LoomView / MatrixPanel / ClothPreview
Transport (only in 3D loom):
  [Play/Pause or Run/Resume] [Step] [pick scrubber / count] [Reset] [More v]
```

Specific changes:

1. Remove the sticky 320 px sidebar for both live and sample modes.
   - Brief history, prompt, run receipt and the revise composer move into a
     slide-over `BriefDrawer` opened by "Edit brief" / a "Brief" button. It holds
     the same `ChatThread` and compact `PromptComposer`, so refinements still add a
     new run to the same design.
   - On mobile the stage is always first; the drawer is full-screen or bottom-sheet
     style and reachable from a visible button. No stage offset by a sidebar.
   - Samples get a compact header: "All samples" link, sample picker, and "Weave
     your own" primary link. Delete the "Saved sample..." card.
   - Main nav gets `Designs` so saved work has a stable entry point; remove the
     duplicated links from the Studio stage/rail.
2. Titles and status:
   - Add a shared `designDisplayName` helper. Use curated sample names; for live
     runs build a short title from the spec (product + structure/variant, for
     example "Scarf · 2/2 twill") with a clean fallback that strips "Design a" and
     cuts at a sensible boundary instead of mid-word. Use it in the workspace
     header, drawer and Designs page.
   - Replace the "dot + Ready + Live design/Sample" line with one useful check
     status: "All checks passed" for clean runs, or "2 findings" as a button that
     opens Checks. Sample context is obvious from the sample header/switcher.
   - Collapse the repeated success lines (receipt "Pattern ready", "Ready",
     "Completed", "Cloth complete · final matrix matches the draft") into the check
     status plus the simulation HUD and one quiet stage footer line.
3. Tabs:
   - Primary tabs: Cloth, Draft, Details.
   - Checks becomes a conditional tab: shown and selected by default when a run
     has findings or validation failed (both on direct load and after submit).
     Find a clean checks summary in Details (first block: "Every check passed.").
   - Update any docs/tests that expect a Checks tab on clean runs.
4. Cloth tab:
   - Remove "Matrix, cell by cell." Put the 3D loom / 2D pattern / Preview switch
     as a compact segmented control in the stage toolbar. Keep `LoomView`,
     `MatrixPanel` and preview content as they are.
   - Show simulation controls only when Cloth is active and 3D loom is selected.
     No transport row under 2D pattern or Preview.
   - Transport simplification for both live and samples:
     - primary button reflects state (Run when created, Pause/Resume when active,
       Replay when completed);
     - Step and Reset stay visible;
     - sample gets the existing scrubber and play control;
     - fast-forward count, Fast-forward and Stop move into a small "More" menu;
     - keep every real API command wired; no simulated or local-only motion;
     - transport/state copy stays plain ("Pick 4 of 8", not "sequence 48 ·
       completion").
   - 2D pattern keeps its own zoom / Fit / Table controls and keyboard hints in a
     compact "How to read this" disclosure rather than an always-on hint bar.
5. Outcome handling (P0 correctness fix in `RunAlerts` + `StudioPage`):
   - Add a shared run-outcome classifier used by initial tab selection, alerts and
     the workspace shell.
   - Clarify / unsupported: replace tabs and empty stage with one outcome panel:
     - Clarify: plain heading "A few details needed before weaving", the question,
       candidate structures as plain options, and primary actions "Revise brief"
       (live, opens drawer with prompt ready) or "Try your own brief" (sample);
       secondary "Browse samples".
     - Unsupported: "Waffle isn't supported yet", the supported structures as plain
       text/buttons, and the same revise / try-own actions.
     - Do not show Cloth / Draft / Checks tabs, "No loom run yet", or the
       simulation note.
   - Validation failure (like invalid symmetry): render one concise alert, then the
     Checks findings. Suppress the raw pipeline error card and the generic
     "The result is usable..." limitations callout when validation findings already
     explain the failure. Hide the usual export menu. Technical codes stay inside
     each finding's "Evidence & coordinates" disclosure.
   - Genuine pipeline errors with no findings: one friendly error panel with Retry
     and "Start a new brief"; technical code only in Details.
   - Show the findings filter row only when there are enough findings to need it or
     put it behind a "Filter" disclosure; for two findings show both clearly.
   - Hide "limited" server-limit prose behind Details; primary copy says what
     limited the result in plain words.
   - Remove the dormant sample callout from `RunAlerts` and all "frozen sample"
     wording from `ExportBar` tooltips/toasts.
6. Details and exports:
   - Rename SpecSummary heading to "What WEAVE understood." and move schema/version
     hash tags into a "Technical details" disclosure. Keep the structure, yarns,
     making and provenance content.
   - Replace the row of tiny format links with one `Export` menu/button: four
     labeled choices (.weave source, JSON data, SVG preview, PNG image) with
     availability reasons in plain words when something was not produced. Use the
     same menu in sample and live workspaces; only the download source differs
     internally.
   - Files, event log and technical details remain on demand under Details.
7. Mobile:
   - Apply stage-first ordering to both live and sample modes.
   - Tabs stick under the header; result header wraps title, check status, Edit
     brief and Export cleanly without pushing the stage down.
   - Remove horizontal overflow and cut-off controls; transport fits in one row
     with "More" overflow.
   - Fix the laptop cut-off seen at 1280x800 by removing the fixed-height rail.

Acceptance:

- Stage is the first main content on mobile for both live and samples; no sidebar
  above it.
- Clean completed run: 3 tabs, single status line, 3D loom default, controls only
  under 3D loom, 1-click views, export menu works for all four formats.
- Invalid symmetry sample opens directly on Checks; no `SESSION_REALIZATION_FAILED`,
  no "creative realization", no "The result is usable"; both findings visible.
- Clarify and unsupported samples show an outcome panel only, with a clear next
  action and no empty tabs.
- Editing the brief in the drawer creates a new run and keeps history; URL updates
  on live submit as today.
- `#/studio?prompt=...&start=1` starts once, strips the flag, and shows a retryable
  error if the API is off.
- WebGL FPS floor, 256x256 performance, 2D canvas interactions and cell inspector
  still pass. `#loom`, `loom-view`, `matrix-panel`, `export-bar` selectors stay
  stable or are updated in tests in the same change.

### WS5. Supporting screens and navigation (P1)

Guided dialog (`AppShell.tsx`):

- Rewrite as 5 short tiles: Writing a brief, Rows and columns, Checks and
  findings, Reading the loom, Reading the draft. Add a small "Export" line if it
  fits; remove "Samples vs. live" and the keyboard matrix tile (those hints belong
  with the matrix control).
- Replace the bottom limitation note with the positive sentence from WS1.
- Use "colors"; keep `#/about` as the place for deeper technical truth.

Saved designs (`DesignsPage.tsx`):

- Add `Designs` to primary and mobile nav.
- New copy: "Your designs stay on this computer. Open one to see its latest
  result." Primary "New design", secondary "Refresh"; error state plain with
  Retry + Browse samples; empty state one sentence, no "API not running" note.
- Rows: human display name (shared helper), optional short prompt excerpt only if
  it adds information, `Updated <date>`, arrow. Remove raw `dsg_...` ids and
  `GET`/`VITE_API_BASE` references. Add a small consistent visual cue (woven tile
  or clay swatch icon) so rows do not read as debug records.

Landing (`Hero.tsx`, `BriefMarquee.tsx`, `StartSpec.tsx`, `StructureArc.tsx`,
`Closing.tsx`, `Faq.tsx`, `EndToEndDemo.tsx`, `landing.css`):

- Hero secondary link -> "Explore the samples".
- `BriefMarquee`: use the cleaned sample metadata, no pills, no prompt quotes if
  they crowd the card, no backend lede. Keep the two-row motion but make cards
  simple links: title, meta, one line, arrow.
- StartSpec / StructureArc: one-click start via `&start=1`, copy updated.
- `How it works`: inherits `EndToEndDemo` cleanup; shorten the section lede to
  remove "Every value below comes from bundled sample runs, not a live server."
- "Runs on your machine": keep three plain benefits (no account, nothing leaves
  your computer, fixed rules) and drop SQLite / Postgres / Docker / API paths from
  the landing page. Those specifics remain in About.
- FAQ: trim internal implementation answers (test-only LLM path, Postgres/Docker
  notes, rule IDs) or route depth to About. Keep the plain answers on what WEAVE
  does, vague briefs, exports, physical loom and where data goes.
- Finale secondary link -> "Browse samples".
- Optional follow-up: StartSpec (5 structures) and StructureArc (9 structures)
  cover the same job. Keep both for now to avoid changing the landing rhythm, but
  unify their labels and one-click behavior. If the page still feels long, fold
  StartSpec into StructureArc.

About:

- Keep the deep "how it works / limits" material, since this is its proper home.
- Update British spellings to US ("colors") and fix any text that still talks
  about "live studio" vs "samples" as backend modes. Keep technical honesty.
- 404 and footer: no change beyond vocabulary consistency.

### WS6. Cleanup, tests and verification (P2)

Data and styles:

- `demoMeta.ts`: new neutral shape; remove `badge`, `tone`, `wash`, `kicker`.
- `GalleryPage.tsx`: remove `STATUS_LEGEND`, status helpers and deleted sections.
- CSS: delete `sample-banner`, `guided-legend`, old `.gallery-card__index/kicker`,
  `.gallery-card__top .chip`, start-guide, sidebar and sample-card rules once no
  component uses them. Replace `.gallery-card__preview` rules with the new tray and
  cloth tile rules in `site.css`; keep responsive rules tidy.
- Delete/mute dormant sample callout styling in `demo.css`.
- Prompt spelling: update "colours" to "colors" in `demoMeta.ts`,
  `structures.ts`, guide copy and the prompt strings in `runs.json` /
  walkthrough copy. Confirm no test asserts on the old spelling.

Tests to update/add:

- `apps/web/e2e/smoke.spec.ts`:
  - landing navigation: new CTA label "Explore the samples"; "How it works" still
    scrolls to `#how-it-works`.
  - Samples: new heading, 8 cards, hrefs, `/samples` and `/demo` still share the
    page, no chips/OK text, no banned words, page height budget.
  - walkthrough: update expected copy (no "Verified deterministic sample run"),
    keep tab/next/prev/ambiguous/fail/result checks.
  - live submit: h1, brief label, submit label, 3D default, 2D switch, view
    controls, export menu `.weave` href.
  - sample workspace: fallback WebGL, 2D switch.
  - new: one-click structure auto-start; Studio example auto-start; invalid sample
    opens Checks with findings and no raw error; clarify sample has no tabs and
    shows the outcome panel; clean run has no Checks tab and Details shows "Every
    check passed."; mobile order stage-before-brief; Designs nav and shelf copy.
  - export toasts contain no "frozen"/"server".
- `apps/web/e2e/perf.spec.ts`: replace the "Matrix, cell by cell." wait with a
  stable cloth test id; keep the 250 ms zoom/fit and 30 FPS gates unchanged.
- Vitest: add unit tests for the run-outcome classifier / initial tab choice,
  `designDisplayName`, and `demoMeta` completeness (8 entries, unique keys, all
  kinds covered). Existing fixture, matrix and draft tests should stay green.
- Accessibility check: keyboard pass across Samples card grid, walkthrough tabs,
  Studio start, workspace tabs, drawer focus trap/return, export menu, outcome
  panels; confirm visible focus and reduced-motion behavior. Run a contrast check
  on the new card tray and labels.
- Route audit: rerun the 52-check route/viewport matrix; add a visible-copy audit
  for banned words and an overflow check at 1440, 1280, 820 and 390 widths.
- Build: `tsc --noEmit`, Vitest, Vite build, Playwright with `workers: 1` (for the
  SwiftShader FPS spec), docs checker.

## 6. Implementation order and rough size

| Order | Workstream | Why first | Size |
| --- | --- | --- | --- |
| 1 | WS1 copy + metadata cleanup + edge-state fixes in `RunAlerts` / initial tab | Stops the worst trust and correctness problems and unblocks the visual rebuild | M |
| 2 | WS2 Samples rebuild (cards, cloth tiles, sections removed, walkthrough cleaned) | Directly addresses the main Samples complaints | M |
| 3 | WS3 Studio start + one-click links from landing | Biggest drop in steps and mobile page height | S-M |
| 4 | WS4 Workspace IA, drawer, tabs, contextual controls, outcome panels, exports | Largest UX gain; depends on WS1 outcome work | L |
| 5 | WS5 Designs, guide, landing, About consistency | Makes the whole product feel like one system | M |
| 6 | WS6 cleanup, tests, screenshots, accessibility and final audit | Verify and lock behavior | M |

Each workstream can be reviewed on its own; WS1 and WS2 are the natural first
review checkpoint.

## 7. Defaults approved before implementation

All five defaults were approved and implemented:

1. One-click start for example tiles and landing structure swatches (auto-run,
   which creates a saved design for each click) instead of prefill-only.
2. Three primary tabs (Cloth, Draft, Details) with Checks appearing only when there
   are findings and opening by default on failures.
3. Add Designs to the primary navigation.
4. Keep both landing structure sections, unify their one-click behavior and copy,
   and revisit merging them only if the landing page still feels too long.
5. Standardize US spelling ("colors") across UI copy and sample prompts.

## 8. Implementation status (2026-12-30)

- [x] WS1 copy and content purge. Primary copy is rewritten across Samples, the
      walkthrough, Studio start, workspace alerts/toasts, Designs, the guide, landing
      and About. Visible prompts and UI copy use US "colors"; em dashes are gone from
      visible copy (empty-cell placeholders use an en dash `–`). The only remaining
      `colours` on screen is the literal DSL keyword inside the generated artifact
      source JSON shown on Details, plus internal data-schema keys/identifiers and
      the embedded DSL source in `runs.json`; visible fixture prompts were updated.
- [x] WS2 Samples rebuild. Short hero, 4x2 cloth-swatch card grid built from real
      `preview_svg` on neutral bone trays, clay props on edge cards, cleaned six-step
      walkthrough, one closing CTA. Removed status pills/legends, yellow banner,
      "What the set covers" notes, backend/sample-meta notes and "No preview produced".
- [x] WS3 Studio start and one-click launch. Single-column start screen with instant
      example runs and no guide/server notes; `studioPromptHref` and both landing
      structure sections (5 `StartSpec` + 9 `StructureArc` swatches) use
      `#/studio?prompt=...&start=1`. Auto-start runs once (ref guard + stripped query),
      keeps the brief on failure with an inline Retry, and prompt links without
      `start=1` only prefill. A successful auto-start removes `start=1` and updates
      the URL to `#/studio/<id>`.
- [x] WS4 workspace refactor. Removed the 320 px sidebar; added `BriefDrawer` (Radix
      dialog), `OutcomePanel`, `ExportBar` menu, shared `runOutcome` classifier and
      `designDisplayName`. Primary tabs are Cloth / Draft / Details; Checks appears
      only with findings and opens selected on failures. Clarify and unsupported show
      a single outcome panel with no tabs. Validation failures show concise findings
      with technical codes kept in disclosures and no raw pipeline/limit error or
      export bar. Transport renders only under Cloth + 3D loom. Export menu has four
      labeled formats with keyboard navigation and clean download toasts. Live mobile
      is stage-first; Brief opens full-width on mobile and returns focus on close.
- [x] WS5 supporting screens and navigation. Designs is in primary and mobile nav,
      lists human display names via `designDisplayName` with no raw ids or API copy;
      guide rewritten around five help tiles; landing, About and 404 copy aligned
      (technical depth stays on About and Details). Both landing structure sections
      remain with unified one-click behavior and copy.
- [x] WS6 cleanup, tests and verification. Removed dead start-guide/sidebar CSS and
      legacy studio selectors from `workspace.css`; added `runOutcome`,
      `designDisplayName` and `demoMeta` unit tests; expanded smoke coverage and
      updated `perf.spec.ts` to wait for the Cloth tab. Ran the full verification
      below and deleted temporary audit scripts.

### Verification log

Environment: Windows, Vite dev server at `127.0.0.1:5173`, uvicorn API at
`127.0.0.1:8000`; nothing committed. Playwright runs with `workers: 1` so the
SwiftShader WebGL FPS check is not disturbed.

- `pnpm exec tsc --noEmit`: passed.
- `pnpm exec vitest run`: 7 files, 42 tests passed (final count after the two
  simulation-sync tests added with the loom rebuild; the pre-loom pass had 40).
- `pnpm exec vite build`: passed.
- `pnpm exec playwright test e2e/smoke.spec.ts`: 10/10 passed. Covers landing nav
  and one-click structure swatches, Samples cards/walkthrough/unified route, edge
  outcomes, live submit/workspace/export/Designs naming, instant Studio examples
  and Edit brief drawer, prompt prefill without `start=1`, auto-start failure with
  Retry, mobile start fit and stage-first results, and non-WebGL loom fallback.
- `pnpm exec playwright test e2e/perf.spec.ts`: 2/2 passed on the final run after
  the loom rebuild. NFR-PERF-06: 256x256 matrix end-to-end 6.51 s, zoom 38.5 ms,
  fit 42.2 ms. NFR-PERF-07: 60.05 fps on SwiftShader (30 fps floor) using the
  software-renderer LOD path. This gate remains host-sensitive; the earlier
  pre-rebuild pass hovered around 31-35 fps solo with 28.3 fps under host load.
- Route/copy audit (`v2-audit-full.mjs`, 88 checks across 1440x900, 1280x800,
  820x1100 and 390x844): 0 console errors, 0 page errors, 0 horizontal overflow,
  0 banned words in primary copy. Samples page height 2807 px at 1440x900 (budget
  <= 3000, down from 4795); grid columns 4 / 4 / 2 / 1 at 1440 / 1280 / 820 / 390.
  Invalid sample opens Checks (2 findings), hides the raw pipeline error and export
  bar; clarify and unsupported have no tablist; Details shows 3 tabs on clean runs;
  export menu fits all viewports; Brief drawer is right-side on desktop and
  full-screen at 390; live auto-start lands on `#/studio/<id>` with title
  "Scarf · 2/2 twill", status "All checks passed", stage-first `loomTop` 330 at 390;
  landing has 5 + 9 structure swatches, all ending in `start=1`. The only banned
  match is `colours` inside the generated source artifact on Details.
- Studio start fit: at 390x844 the start page is 844 px (no scroll with example
  disclosures closed), textarea bottom 413 and submit bottom 534; heading, textarea
  and button are above the fold. Desktop primary controls end at y=555 (1440x900)
  and y=555 (1280x800). Note: the page fills the viewport via layout min-height
  rather than staying under 760 px, but no scroll is needed.
- Keyboard, focus and contrast checks: Samples card focus outline is visible
  (2px iris), reduced-motion mode reduces transitions/animations to ~0, walkthrough
  tabs move/select with ArrowRight, export menu supports ArrowUp/Down/Home/End and
  Escape returns focus to the toggle, Brief drawer traps Tab and returns focus on
  close, sample export downloads a `.weave` file and shows "Source file downloaded."
  with no frozen/server wording. Contrast: ink on white 19.46, meta gray on white
  5.01, summary #384252 on white 10.15, ink on bone tray 17.57, iris focus on white
  5.13.
- `python scripts/check_docs.py`: passed after these updates.
- Not covered by a fixture: the complete-run-with-limits callout (`limitSummary`
  in `RunAlerts.tsx`); the invalid fixture exercises only the failure path. Code
  path is wired but not exercised end-to-end by the bundled samples.

## 9. 3D loom rebuild (follow-up, 2026-12-30)

Goal: replace the boxy pale loom with a detailed warm wooden studio floor loom
while keeping the existing soft daylight app shell, real simulation wiring and
selectors (`#loom`, `loom-view`, `loom-canvas-host`, `data-renderer`).

### What changed

- `Loom3DScene.tsx` rebuilt around merged static frame/beech/walnut/steel/brass
  geometries and procedural canvas textures (wood grain, wound warp roll, woven
  cloth roll, studio floor with baked shadow). The model includes floor-loom
  posts and A-frame braces, feet, top/side beams, back rest, handwheel and cloth
  crank, warp beam, hanging heddle frames on cords with heddles, instanced warp
  ends, slatted beater/reed (swings on `beat_up`), treadles, woven cloth ribbon
  and cloth roll, and an extruded boat shuttle with weft thread.
- Real state: shaft lift from `shaftPositions`/threading, pick and committed
  cloth from simulation state/events and the final matrix, cloth and roll texture
  colors from real `previewCells` warp/weft data, cloth roll grows with committed
  picks, beater swings in `beat_up`, the active treadle is pressed from
  `draft.treadling`/tie-up at the current pick, and the shuttle travels across
  the shed during `weft_insertion` and rests on the cloth otherwise.
  `loomModel.ts` computes `treadleCount` and `activeTreadle`.
- Studio presentation: transparent WebGL canvas over a dark radial-gradient
  stage (`.loom-canvas-host`) with a baked floor/shadow plane, warm key light,
  cool rim and fill; bone `loom-bar`/`loom-toolbar` chrome stays light so the
  dark backdrop stays inside the loom stage, and loading plus the orbit hint are
  restyled for the dark stage. `FloatingAccents` was removed.
- Camera: landmark-based binary-search fit (`FRAMING_POINTS`, `fitPreset`,
  `PRESET_DIRECTIONS`) recenters and fits posts/feet, top beams, handwheel,
  cranks, both beams/rolls, treadle tips and the front stretcher. The default
  direction `(0.38, 0.3, 0.87)` keeps the near post clear of cloth and shuttle;
  Front/Top/Side presets fit the whole loom and refit on container resize until
  the user orbits manually. FOV 34, margins 0.91 x / 0.86 y, zoom clamped 3.5-30.
- Performance and accessibility: demand-rendered frameloop, IntersectionObserver
  pause with a 200 px margin, software-renderer LOD (dpr 0.75, no antialias,
  smaller procedural textures, fewer warp ends/segments; the hardware path uses
  dpr [1, 1.75], antialias and up to 48 instanced warp ends), full geometry,
  material and texture disposal on unmount. `reducedMotion` disables damping and
  transitions, snaps shafts/beater/treadles/shuttle to their state positions,
  and turns off orbit damping while keeping manual rotation available. The
  WebGL fallback (`LoomFallback`) and context-loss path are unchanged.
- Live simulation sync fix found while checking the rebuilt loom: the backend
  reset response returns `status: "created"` with `matches: false`, which the UI
  had treated as a failed cloth. `simulation.ts` now only treats
  `matches: false` as a failure when the run is terminal and clears
  match/final-matrix fields on reset; `StudioPage` no longer falls back to stale
  `activeRun` matches/final matrix after a live reset; `buildLoomModel` only
  counts mismatches/`ok: false` on terminal runs. Two reducer tests cover reset
  and false-match snapshots.

### Loom verification

- Screenshot pass at 1440x900 (default/front/top/side), 1280x900 and 390x844:
  all rendered `data-renderer="webgl"` with 0 console/page errors; the whole
  loom is framed on desktop and mobile, cloth and shuttle stay visible and are
  not blocked by the near post, and Front/Top/Side fit.
- Live/intermediate states via the demo trace scrubber: Shedding, Weft insertion,
  Beat-up and Take-up across picks 1-7 change shaft lift, beater, shuttle/weft
  thread and cloth roll; non-scarf demos (cushion/throw/placemat) use their own
  preview colors; the reduced-motion run at 1280x900 rendered WebGL with
  transition durations ~0 and instant scrubbed state (Weft insertion).
- Live reset check after the fix: Reset -> Idle, "No picks committed yet · warp
  sheet only"; Step x4 commits 1-4 of 16 picks with no error banner.
- `pnpm exec tsc --noEmit`: passed.
- `pnpm exec vitest run`: 7 files, 42 tests passed.
- `pnpm exec vite build`: passed (lazy `Loom3DScene` chunk ~994 kB raw / 269 kB
  gzip; the Vite large-chunk warning remains).
- `pnpm exec playwright test e2e/smoke.spec.ts`: 10/10 passed.
- `pnpm exec playwright test e2e/perf.spec.ts`: 2/2 passed with `workers: 1` and
  no concurrent host load:
  - NFR-PERF-06: e2e 6510 ms, zoom 38.5 ms, fit 42.2 ms (< 250 ms).
  - NFR-PERF-07: 60.05 fps over 181 frames / 3.014 s on SwiftShader WebGL
    (`ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero) ...))`), canvas
    928x344 at 1280x900 through the software LOD path; floor >= 30 fps. An
    earlier post-rebuild run measured 60.28 fps.
- `python scripts/check_docs.py`: passed after these updates.

### Loom limitations

- No physical GPU was available in this environment; the hardware-quality path
  (higher dpr, antialias, larger textures, more warp ends) is code-reviewed and
  typechecked but only the SwiftShader software path was benchmarked and
  screenshotted.
- The reference inspiration image was not present in the repo or temp folders,
  so the rebuild followed the written description; proportions and palette are
  an interpretation, not a pixel match.
- The 3D loom remains an illustrative view rather than a physical engineering
  model; the About/FAQ/Bento caveat stays.
- `Loom3DScene` is a large lazy chunk (~994 kB raw / 269 kB gzip) loaded only
  when the 3D loom is shown.

## 10. Audit fixes and loom relight follow-up (2026-12-31)

This follow-up resolves the issues in `docs/audit-2026-12-31.md` and supersedes the dark-stage
and software-LOD numbers in section 9. Audit artifacts were left untouched and nothing was
committed.

### What changed

- Studio routing (AUD-01), drawer layering (AUD-04), live transport capabilities/replay/error copy
  (AUD-02/03) and the collision-aware More menu (AUD-05).
- Honest demo/live exports (AUD-06): live JSON/SVG/PNG are generated from the loaded run (raw JSON
  record, colored SVG preview, colored PNG from preview cells) with matching labels and toasts;
  `.weave` keeps the exact backend export.
- Shared naming (AUD-07/08): `weave_api/naming.py` derives product + structure names, persists
  auto-managed names on runs while preserving curated names, and exposes `display_name` on list
  and run responses; `designDisplayName` mirrors the rules for the client; legacy rows derive on
  read.
- Details/findings/fallback polish (AUD-09/10/11/12/13), 2D pattern presentation (AUD-14), copy
  cleanup (AUD-15/17), and export menu roving focus (AUD-16).
- Loom white-studio relight and sharpening: white studio lighting rig, floor pool with scaled
  shadow, exposure 1.04, full-detail software textures/anisotropy, native CSS-resolution DPR 1.0
  on SwiftShader, hardware MSAA and DPR range unchanged; NFR-PERF-07 remains above the 30 FPS
  floor at about 60 FPS idle.

### Verification

- `pnpm exec tsc --noEmit`: passed.
- `pnpm exec vitest run`: 7 files / 46 tests passed.
- `pnpm exec vite build`: passed (existing large-chunk warning).
- `.venv\Scripts\python.exe -m pytest tests/api -q`: 58 tests passed.
- `pnpm exec playwright test e2e/smoke.spec.ts e2e/audit-fixes.spec.ts`: 19/19 passed (10 smoke +
  9 audit regression tests).
- `pnpm exec playwright test e2e/perf.spec.ts`: 2/2 passed. NFR-PERF-06 zoom 21.2 ms, fit
  38.6 ms; NFR-PERF-07 60.27 fps on SwiftShader WebGL, canvas 1238x459 at 1280x900.
- Visual screenshots: 2D pattern desktop/mobile, non-WebGL fallback desktop/mobile and mobile
  More menu geometry pass; drawer close target reachable at both viewports.
- `python scripts/check_docs.py`: passed after these updates.

### Remaining caveats

- No physical GPU was available; hardware rendering and MSAA are code-reviewed/typechecked only.
- Legacy duplicate product/structure rows can still share a display name; there is no schema
  migration because names derive on read and persist on the next run.
- The audit-created local database contains legacy designs and deterministic simulation rows; a
  few prompts that exactly reuse an old draft's simulation id can show that run's stored state.

The API and Vite servers remain running for review.
