import type { Design } from "../types";

export type DemoKey =
  | "scarf"
  | "cushion"
  | "throw"
  | "apron"
  | "placemat"
  | "invalid-symmetry"
  | "unsupported-waffle"
  | "clarify";

export type DemoKind = "complete" | "needs-detail" | "unsupported" | "invalid";

export interface DemoEntry {
  key: DemoKey;
  designId: string;
  name: string;
  /** Short factual line used on cards and in the sample switcher. */
  meta: string;
  /** One or two plain sentences describing what the sample shows. */
  summary: string;
  prompt: string;
  kind: DemoKind;
  /** Optional clay prop for samples with no cloth preview. */
  art?: "spool" | "loop" | "knot";
}

export const DEMO_ENTRIES: DemoEntry[] = [
  {
    key: "scarf",
    designId: "dsg_demo_scarf",
    name: "Navy & cream twill scarf",
    meta: "Scarf · 2/2 twill",
    summary: "A checked navy and cream scarf with a fringed finish.",
    prompt:
      "Design a scarf in 2/2 twill 8x8, colors navy and cream, 24 ends per cm, 22 picks per cm, 16 cm wide and 150 cm long, with a fringed finish.",
    kind: "complete",
  },
  {
    key: "cushion",
    designId: "dsg_demo_cushion",
    name: "Sage & oat cushion cover",
    meta: "Cushion · twill + checker motif",
    summary: "A twill ground with a checker panel called Front.",
    prompt:
      "Design a cushion cover in 2/2 twill 8x8, colors sage and oat, 45 cm square, with a checker motif panel called Front.",
    kind: "complete",
  },
  {
    key: "throw",
    designId: "dsg_demo_throw",
    name: "Rust throw",
    meta: "Throw · 2/2 twill · 16 × 16",
    summary: "A soft rust throw in a 16 by 16 twill repeat.",
    prompt:
      "Design a throw in 2/2 twill 16x16, colors rust and cream, 24 ends per cm, 20 picks per cm, with a fringed finish.",
    kind: "complete",
  },
  {
    key: "apron",
    designId: "dsg_demo_apron",
    name: "Stone & charcoal apron",
    meta: "Apron · twill + stripes",
    summary: "An apron brief that pairs product details with a striped motif.",
    prompt: "Design an apron in 2/2 twill 8x8, colors stone and charcoal, with stripes.",
    kind: "complete",
  },
  {
    key: "placemat",
    designId: "dsg_demo_placemat",
    name: "Indigo herringbone placemat",
    meta: "Placemat · herringbone · 8 × 4",
    summary: "An indigo and ecru herringbone placemat in a 4 by 8 repeat.",
    prompt:
      "Design a placemat in 2/2 herringbone 8x4, colors indigo and ecru, 30 cm x 45 cm.",
    kind: "complete",
  },
  {
    key: "invalid-symmetry",
    designId: "dsg_demo_invalid_symmetry",
    name: "A twill that fails symmetry",
    meta: "Twill · failing checks",
    summary: "Symmetry checks fail at exact coordinates, so no draft or cloth is made.",
    prompt:
      "A cotton 2/2 twill, 8 by 8, with max float warp 2 crossings and symmetry vertical.",
    kind: "invalid",
    art: "loop",
  },
  {
    key: "unsupported-waffle",
    designId: "dsg_demo_unsupported_waffle",
    name: "Waffle weave, not supported yet",
    meta: "Waffle · outside the library",
    summary: "Waffle is outside the supported structures, so WEAVE says so plainly.",
    prompt: "Weave a waffle weave bath towel in cream cotton.",
    kind: "unsupported",
    art: "spool",
  },
  {
    key: "clarify",
    designId: "dsg_demo_clarify",
    name: "A vague brief asks for more",
    meta: "Vague brief · clarification",
    summary: "The brief is too vague, so WEAVE stops and asks which structure to weave.",
    prompt: "Make me something nice.",
    kind: "needs-detail",
    art: "knot",
  },
];

export function demoEntryByKey(key: string | null | undefined): DemoEntry | undefined {
  return DEMO_ENTRIES.find((entry) => entry.key === key);
}

export function demoEntryByDesignId(designId: string | null | undefined): DemoEntry | undefined {
  return DEMO_ENTRIES.find((entry) => entry.designId === designId);
}

export function demoDesign(entry: DemoEntry): Design {
  return {
    id: entry.designId,
    name: entry.name,
    created_at: "2026-12-24T10:00:00Z",
    updated_at: "2026-12-24T10:00:00Z",
  };
}

export interface StudioExample {
  id: string;
  label: string;
  prompt: string;
  hint: string;
  kind: "weave" | "edge";
}

export const STUDIO_EXAMPLES: StudioExample[] = [
  {
    id: "scarf",
    label: "Scarf",
    prompt: DEMO_ENTRIES[0].prompt,
    hint: "2/2 twill · fringe",
    kind: "weave",
  },
  {
    id: "cushion",
    label: "Cushion",
    prompt: DEMO_ENTRIES[1].prompt,
    hint: "motif panel",
    kind: "weave",
  },
  {
    id: "throw",
    label: "Throw",
    prompt: DEMO_ENTRIES[2].prompt,
    hint: "16×16 twill",
    kind: "weave",
  },
  {
    id: "apron",
    label: "Apron",
    prompt: DEMO_ENTRIES[3].prompt,
    hint: "stripes",
    kind: "weave",
  },
  {
    id: "placemat",
    label: "Placemat",
    prompt: DEMO_ENTRIES[4].prompt,
    hint: "herringbone 8×4",
    kind: "weave",
  },
  {
    id: "invalid-symmetry",
    label: "Invalid symmetry",
    prompt: DEMO_ENTRIES[5].prompt,
    hint: "fails checks",
    kind: "edge",
  },
  {
    id: "unsupported-waffle",
    label: "Unsupported waffle",
    prompt: DEMO_ENTRIES[6].prompt,
    hint: "not supported yet",
    kind: "edge",
  },
  {
    id: "clarify",
    label: "Clarify",
    prompt: DEMO_ENTRIES[7].prompt,
    hint: "needs details",
    kind: "edge",
  },
];
