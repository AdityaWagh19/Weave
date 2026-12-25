/**
 * Deterministic showcase structures for the landing page.
 *
 * Interlacement matrices are computed with the same canonical rules as the
 * WEAVE pattern generators (rows = picks / weft, columns = ends / warp,
 * 1 = warp over weft). They are visual previews only; the backend remains the
 * authority for every real run.
 *
 * Every prompt below was checked against the local BaselineAdapter and
 * returns status=ok with the structure, repeat and variant shown here.
 */

export type WeaveMatrix = number[][];

export interface SwatchPalette {
  frame: string;
  ink: string;
  inkSoft: string;
  light: string;
  orb: string;
}

export interface ShowcaseStructure {
  id: string;
  name: string;
  shortName: string;
  family: string;
  variant: string;
  repeat: string;
  hint: string;
  description: string;
  prompt: string;
  palette: SwatchPalette;
  matrix: WeaveMatrix;
}

function mod(value: number, period: number): number {
  return ((value % period) + period) % period;
}

function plainBlock(height: number, width: number): WeaveMatrix {
  const block = [
    [1, 0],
    [0, 1],
  ];
  return Array.from({ length: height }, (_, row) =>
    Array.from({ length: width }, (_, col) => block[row % 2][col % 2]),
  );
}

function twillMatrix(
  warpOver: number,
  weftOver: number,
  rows: number,
  cols: number,
  direction: "right" | "left" = "right",
): WeaveMatrix {
  const period = warpOver + weftOver;
  return Array.from({ length: rows }, (_, pick) =>
    Array.from({ length: cols }, (_, end) => {
      const offset = direction === "right" ? end - pick : end + pick;
      return mod(offset, period) < warpOver ? 1 : 0;
    }),
  );
}

function diamondMatrix(warpOver: number, weftOver: number): WeaveMatrix {
  const period = warpOver + weftOver;
  const block = twillMatrix(warpOver, weftOver, period, period);
  const reverseCols = (m: WeaveMatrix) => m.map((row) => [...row].reverse());
  const reverseRows = (m: WeaveMatrix) => [...m].map((row) => [...row]).reverse();
  const top = block.map((row, index) => [...row, ...reverseCols(block)[index]]);
  const bottomBlock = reverseRows(block);
  const bottom = bottomBlock.map((row, index) => [...row, ...reverseCols(bottomBlock)[index]]);
  return [...top, ...bottom];
}

function herringboneMatrix(
  warpOver: number,
  weftOver: number,
  blockWidth: number,
  repeatWarp: number,
  repeatWeft: number,
): WeaveMatrix {
  const period = warpOver + weftOver;
  return Array.from({ length: repeatWeft }, (_, pick) =>
    Array.from({ length: repeatWarp }, (_, end) => {
      const blockIndex = Math.floor(end / blockWidth);
      const local = end % blockWidth;
      const direction = blockIndex % 2 === 0 ? "right" : "left";
      const offset = direction === "right" ? local - pick : local + pick;
      return mod(offset, period) < warpOver ? 1 : 0;
    }),
  );
}

function satinMatrix(period: number, move: number): WeaveMatrix {
  return Array.from({ length: period }, (_, pick) =>
    Array.from({ length: period }, (_, end) => (mod(end - move * pick, period) === 0 ? 0 : 1)),
  );
}

export const STRUCTURE_PROMPTS = {
  plain: "Design a placemat in plain weave 8x8, colours beige and brown.",
  basket: "Design a placemat in basket 2/2 8x8, colours cream and gold.",
  twill22:
    "Design a scarf in 2/2 twill 8x8, colours navy and cream, 24 ends per cm, 22 picks per cm, 16 cm wide and 150 cm long, with a fringed finish.",
  twill21: "Design a scarf in 2/1 twill 6x6, colours navy and cream.",
  twill31: "Design a throw in 3/1 twill 8x8, colours brown and cream.",
  satin5: "Design a scarf in 5-end warp satin, move 2, with a 5x5 repeat, colours navy and gold.",
  satin8: "Design a scarf in 8-end warp satin, move 3, with an 8x8 repeat, colours navy and gold.",
  diamond: "Design a cushion cover in diamond 2/2 8x8, colours cream and brown.",
  herringbone:
    "Design a placemat in 2/2 herringbone 8x4, colours indigo and ecru, 30 cm x 45 cm.",
} as const;

export function studioPromptHref(prompt: string): string {
  return `#/studio?prompt=${encodeURIComponent(prompt)}`;
}

/** Href for the live studio pre-filled with a structure prompt. */
export function structureHref(structure: Pick<ShowcaseStructure, "prompt">): string {
  return studioPromptHref(structure.prompt);
}

/** Arc order: the flagship 2/2 twill sits at the crown of the arch. */
export const SHOWCASE_STRUCTURES: ShowcaseStructure[] = [
  {
    id: "plain",
    name: "Plain weave",
    shortName: "Plain",
    family: "plain",
    variant: "plain",
    repeat: "8 × 8",
    hint: "8 × 8 repeat",
    description: "The simplest over-under interlacement. Balanced, even and sturdy.",
    prompt: STRUCTURE_PROMPTS.plain,
    palette: { frame: "#cce7ff", ink: "#1d4ed8", inkSoft: "#93b4f5", light: "#e9f2ff", orb: "linear-gradient(140deg,#eef7ff,#bcdcff 60%,#8dc2ff)" },
    matrix: plainBlock(8, 8),
  },
  {
    id: "basket",
    name: "Basket 2/2",
    shortName: "Basket",
    family: "basket",
    variant: "2/2",
    repeat: "8 × 8",
    hint: "8 × 8 repeat",
    description: "Two-by-two blocks that read like plain weave at double scale. Soft, with a clear checker texture.",
    prompt: STRUCTURE_PROMPTS.basket,
    palette: { frame: "#fff2be", ink: "#a16207", inkSoft: "#e6c46a", light: "#fff8dd", orb: "linear-gradient(140deg,#fffbea,#ffeaa0 60%,#ffd35f)" },
    matrix: plainBlock(8, 8).map((row, y) => row.map((_, x) => ((Math.floor(x / 2) + Math.floor(y / 2)) % 2 === 0 ? 1 : 0))),
  },
  {
    id: "twill-2-1",
    name: "Twill 2/1",
    shortName: "Twill 2/1",
    family: "twill",
    variant: "2/1",
    repeat: "6 × 6",
    hint: "6 × 6 repeat",
    description: "A lighter twill — two ends up, one down — so more of the warp colour shows on the face.",
    prompt: STRUCTURE_PROMPTS.twill21,
    palette: { frame: "#f1e6ff", ink: "#6d28d9", inkSoft: "#c4a6f5", light: "#f3ebff", orb: "linear-gradient(140deg,#faf5ff,#e2ccff 60%,#c3a1f5)" },
    matrix: twillMatrix(2, 1, 6, 6),
  },
  {
    id: "twill-3-1",
    name: "Twill 3/1",
    shortName: "Twill 3/1",
    family: "twill",
    variant: "3/1",
    repeat: "8 × 8",
    hint: "8 × 8 repeat",
    description: "A steep, pronounced diagonal with three ends up to one down. Long floats give a bold face.",
    prompt: STRUCTURE_PROMPTS.twill31,
    palette: { frame: "#ffd1b8", ink: "#c2410c", inkSoft: "#f0a27f", light: "#fff0e6", orb: "linear-gradient(140deg,#fff4ec,#ffd8c2 60%,#ffb48e)" },
    matrix: twillMatrix(3, 1, 8, 8),
  },
  {
    id: "twill-2-2",
    name: "Twill 2/2",
    shortName: "Twill 2/2",
    family: "twill",
    variant: "2/2",
    repeat: "8 × 8",
    hint: "8 × 8 repeat",
    description: "Even diagonal ribs, two up and two down. The balanced default for scarves, throws and cushions.",
    prompt: STRUCTURE_PROMPTS.twill22,
    palette: { frame: "#d3f6e3", ink: "#0f766e", inkSoft: "#8bd8c7", light: "#e8fbf1", orb: "linear-gradient(140deg,#f2fff9,#c6f2df 60%,#8fe0c0)" },
    matrix: twillMatrix(2, 2, 8, 8),
  },
  {
    id: "satin-5",
    name: "Satin 5-end",
    shortName: "Satin 5",
    family: "satin",
    variant: "5-end",
    repeat: "5 × 5",
    hint: "5 × 5 repeat",
    description: "A smooth, glossy face with long floats and few interlacing points. Five-end repeat, move 2, warp face.",
    prompt: STRUCTURE_PROMPTS.satin5,
    palette: { frame: "#e4ccff", ink: "#5b21b6", inkSoft: "#b898f0", light: "#f1e6ff", orb: "linear-gradient(140deg,#f8f0ff,#dcc2ff 60%,#b795f2)" },
    matrix: satinMatrix(5, 2),
  },
  {
    id: "satin-8",
    name: "Satin 8-end",
    shortName: "Satin 8",
    family: "satin",
    variant: "8-end",
    repeat: "8 × 8",
    hint: "8 × 8 repeat",
    description: "A denser satin with eight ends and a move of three for a fluid, reflective surface.",
    prompt: STRUCTURE_PROMPTS.satin8,
    palette: { frame: "#c2e9ff", ink: "#0369a1", inkSoft: "#7cc3e8", light: "#e4f5ff", orb: "linear-gradient(140deg,#effaff,#c2e9ff 60%,#8fd3f7)" },
    matrix: satinMatrix(8, 3),
  },
  {
    id: "diamond-2-2",
    name: "Diamond 2/2",
    shortName: "Diamond",
    family: "diamond",
    variant: "2/2",
    repeat: "8 × 8",
    hint: "8 × 8 repeat",
    description: "A mirrored twill block that closes into nested diamonds across an 8 × 8 repeat.",
    prompt: STRUCTURE_PROMPTS.diamond,
    palette: { frame: "#ffd1c8", ink: "#be123c", inkSoft: "#f09aa8", light: "#ffe8e6", orb: "linear-gradient(140deg,#fff3f1,#ffd1c8 60%,#f4a3ab)" },
    matrix: diamondMatrix(2, 2),
  },
  {
    id: "herringbone-2-2",
    name: "Herringbone 2/2",
    shortName: "Herringbone",
    family: "herringbone",
    variant: "2/2",
    repeat: "8 × 4",
    hint: "8 × 4 repeat",
    description: "Alternating twill directions meet in a broken zigzag. Eight ends by four picks, four-end block.",
    prompt: STRUCTURE_PROMPTS.herringbone,
    palette: { frame: "#bfe9d2", ink: "#166534", inkSoft: "#7fc9a3", light: "#e4f8ec", orb: "linear-gradient(140deg,#f0fff6,#bfe9d2 60%,#7fd6ae)" },
    matrix: herringboneMatrix(2, 2, 4, 8, 4),
  },
];

/** Plain-language "start from a structure" shortcuts under the hero. */
export interface OrbitStructure {
  id: string;
  label: string;
  hint: string;
  prompt: string;
  palette: SwatchPalette;
  matrix: WeaveMatrix;
  orbClass: string;
}

function pick(id: string): ShowcaseStructure {
  const found = SHOWCASE_STRUCTURES.find((item) => item.id === id);
  if (!found) throw new Error(`Unknown showcase structure: ${id}`);
  return found;
}

export const ORBIT_STRUCTURES: OrbitStructure[] = [
  {
    id: "plain",
    label: "Plain weave",
    hint: "over-under",
    prompt: STRUCTURE_PROMPTS.plain,
    palette: pick("plain").palette,
    matrix: pick("plain").matrix,
    orbClass: "orb--powder",
  },
  {
    id: "twill",
    label: "Twill",
    hint: "2/2 diagonal",
    prompt: STRUCTURE_PROMPTS.twill22,
    palette: pick("twill-2-2").palette,
    matrix: pick("twill-2-2").matrix,
    orbClass: "orb--mint",
  },
  {
    id: "satin",
    label: "Satin",
    hint: "5-end, move 2",
    prompt: STRUCTURE_PROMPTS.satin5,
    palette: pick("satin-5").palette,
    matrix: pick("satin-5").matrix,
    orbClass: "orb--lavender",
  },
  {
    id: "diamond",
    label: "Diamond",
    hint: "mirrored twill",
    prompt: STRUCTURE_PROMPTS.diamond,
    palette: pick("diamond-2-2").palette,
    matrix: pick("diamond-2-2").matrix,
    orbClass: "orb--peach",
  },
  {
    id: "herringbone",
    label: "Herringbone",
    hint: "broken zigzag",
    prompt: STRUCTURE_PROMPTS.herringbone,
    palette: pick("herringbone-2-2").palette,
    matrix: pick("herringbone-2-2").matrix,
    orbClass: "orb--solar",
  },
];

export { twillMatrix, plainBlock };
