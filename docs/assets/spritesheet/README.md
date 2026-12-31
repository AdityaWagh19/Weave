# WEAVE illustration assets spritesheet

Replaced from the supplied art sheet and wired into the site on 2026-12-29. The original source sheet is not retained in the repository; the derived sprites and WebP copies below are the committed assets.

Logos are intentionally **not** included. They stay at `apps/web/public/brand/weave-lockup.png`, `apps/web/public/brand/weave-mark.png` and `apps/web/public/favicon.png`.

## Files

- `weave-spritesheet.png` — transparent spritesheet, 3 columns x 7 rows, each cell 1024x1024 px, gap 48 px, sheet 3264x7552 px.
- `weave-spritesheet-labeled.png` — same order on a light guide with ids, names, source components and where each asset appears.
- `sprites/<id>.png` — one 1024x1024 px transparent PNG per sprite (21 files). The site serves optimized WebP copies of these files from `apps/web/public/illustrations/<id>.webp`.
- `spritesheet.json` — machine-readable manifest with sheet cell and content-box coordinates, source component paths, props and usage.

## Layout

Sprites are ordered row-major, 3 per row. Each cell is 1024 px square with the artwork centered in the same 840 px safe content box (92 px padding around it). The clean sheet has a transparent background.

## Sprite map

| # | Sprite id | Asset | Group | Source component | Props / variant |
| --- | --- | --- | --- | --- | --- |
| 1 | `clay-mascot-wave` | Loomi mascot, waving | characters | `apps/web/src/components/clay/ClayMascot.tsx` | mood="wave" |
| 2 | `clay-mascot-cheer` | Loomi mascot, cheering | characters | `apps/web/src/components/clay/ClayMascot.tsx` | mood="cheer" |
| 3 | `woven-puff` | Roving puff cloud | characters | `apps/web/src/components/clay/WovenPuff.tsx` | tone="white" (default) |
| 4 | `woven-knot-iris` | Knot buddy, iris | characters | `apps/web/src/components/clay/WovenKnotBuddy.tsx` | palette="iris" |
| 5 | `woven-knot-peach` | Knot buddy, peach | characters | `apps/web/src/components/clay/WovenKnotBuddy.tsx` | palette="peach" |
| 6 | `woven-knot-lavender` | Knot buddy, lavender | characters | `apps/web/src/components/clay/WovenKnotBuddy.tsx` | palette="lavender" |
| 7 | `woven-knot-solar` | Knot buddy, solar | characters | `apps/web/src/components/clay/WovenKnotBuddy.tsx` | palette="solar" |
| 8 | `yarn-spool-peach` | Yarn spool, peach | characters | `apps/web/src/components/clay/YarnSpool.tsx` | palette="peach" |
| 9 | `yarn-spool-lavender` | Yarn spool, lavender | characters | `apps/web/src/components/clay/YarnSpool.tsx` | palette="lavender" |
| 10 | `flying-shuttle` | Flying shuttle | props | `apps/web/src/components/clay/FlyingShuttle.tsx` | default |
| 11 | `clay-weave-tile` | Woven clay tile | props | `apps/web/src/components/clay/ClayWeaveTile.tsx` | default |
| 12 | `thread-loop` | Needle and thread loop | props | `apps/web/src/components/clay/ThreadLoop.tsx` | default |
| 13 | `woven-loop` | Interlocking woven loops | props | `apps/web/src/components/clay/PatternSwatchCard.tsx` | default |
| 14 | `wrapped-yarn-bead-iris` | Wrapped yarn bead, iris | props | `apps/web/src/components/clay/WrappedYarnBead.tsx` | palette="iris" |
| 15 | `wrapped-yarn-bead-sky` | Wrapped yarn bead, sky | props | `apps/web/src/components/clay/WrappedYarnBead.tsx` | palette="sky" |
| 16 | `stitch-mark-iris` | Stitch mark, iris | accents | `apps/web/src/components/clay/StitchMark.tsx` | tone="iris" |
| 17 | `stitch-mark-peach` | Stitch mark, peach | accents | `apps/web/src/components/clay/StitchMark.tsx` | tone="peach" |
| 18 | `stitch-mark-solar` | Stitch mark, solar | accents | `apps/web/src/components/clay/StitchMark.tsx` | tone="solar" |
| 19 | `stitch-mark-lavender` | Stitch mark, lavender | accents | `apps/web/src/components/clay/StitchMark.tsx` | tone="lavender" |
| 20 | `stitch-mark-mint` | Stitch mark, mint | accents | `apps/web/src/components/clay/StitchMark.tsx` | tone="mint" |
| 21 | `clay-loom` | Loomi at the loom | characters | `apps/web/src/components/clay/ClayLoom.tsx` | default |

## Not replaced / not in the sheet

- Brand logos: lockup, mark and favicon (kept in `apps/web/public/brand/` and `apps/web/public/favicon.png`).
- `clay-puff` background drift: the supplied sheet has no equivalent for the soft white-clay backdrop behind the hero, StartSpec and About hero, so `ClayPuff` remains an inline SVG background shape.
- WeaveSwatch pattern thumbnails: generated from weave matrices at runtime.
- 3D loom and fabric: live WebGL scene driven by the draft and simulation.
- Lucide UI icons: icon library components, not standalone artwork.
- Generated design previews and exports.

## Replacing the assets again

Keep the same sprite ids and 1024x1024 px transparent format. Put the artwork inside the 840x840 px safe content box (centered) so existing placements, sizes and float animations stay unchanged. Drop replacements into `apps/web/public/illustrations/<id>.webp` and update `sprites/` plus this README if you want the handoff folder to match.
