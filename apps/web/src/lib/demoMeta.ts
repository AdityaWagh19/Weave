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

export interface DemoEntry {
  key: DemoKey;
  designId: string;
  name: string;
  prompt: string;
  kicker: string;
  badge: string;
  tone: "ok" | "error" | "warn";
  blurb: string;
  wash: "mint" | "lavender" | "powder" | "solar" | "peach";
}

export const DEMO_ENTRIES: DemoEntry[] = [
  {
    key: "scarf",
    designId: "dsg_demo_scarf",
    name: "Navy & cream twill scarf",
    prompt:
      "Design a scarf in 2/2 twill 8x8, colours navy and cream, 24 ends per cm, 22 picks per cm, 16 cm wide and 150 cm long, with a fringed finish.",
    kicker: "Scarf · 2/2 twill · 8×8",
    badge: "OK",
    tone: "ok",
    blurb: "Full pipeline: DesignSpec, draft, 8-pick simulation, preview and exports.",
    wash: "mint",
  },
  {
    key: "cushion",
    designId: "dsg_demo_cushion",
    name: "Sage & oat cushion cover",
    prompt:
      "Design a cushion cover in 2/2 twill 8x8, colours sage and oat, 45 cm square, with a checker motif panel called Front.",
    kicker: "Cushion · twill + checker motif",
    badge: "OK",
    tone: "ok",
    blurb: "Creative lowering with a motif panel; inspect panel/motif metadata per cell.",
    wash: "lavender",
  },
  {
    key: "throw",
    designId: "dsg_demo_throw",
    name: "Rust throw",
    prompt:
      "Design a throw in 2/2 twill 16x16, colours rust and cream, 24 ends per cm, 20 picks per cm, with a fringed finish.",
    kicker: "Throw · 2/2 twill · 16×16",
    badge: "OK",
    tone: "ok",
    blurb: "A 16×16 matrix with repeat-unit view and a 96-event simulation trace.",
    wash: "peach",
  },
  {
    key: "apron",
    designId: "dsg_demo_apron",
    name: "Stone & charcoal apron",
    prompt: "Design an apron in 2/2 twill 8x8, colours stone and charcoal, with stripes.",
    kicker: "Apron · twill + stripes",
    badge: "OK",
    tone: "ok",
    blurb: "Physical product context alongside a striped creative motif.",
    wash: "powder",
  },
  {
    key: "placemat",
    designId: "dsg_demo_placemat",
    name: "Indigo herringbone placemat",
    prompt:
      "Design a placemat in 2/2 herringbone 8x4, colours indigo and ecru, 30 cm x 45 cm.",
    kicker: "Placemat · herringbone · 8×4",
    badge: "OK",
    tone: "ok",
    blurb: "Non-square matrix (4 picks × 8 ends) with a declared 8×4 repeat.",
    wash: "solar",
  },
  {
    key: "invalid-symmetry",
    designId: "dsg_demo_invalid_symmetry",
    name: "Invalid symmetry example",
    prompt:
      "A cotton 2/2 twill, 8 by 8, with max float warp 2 crossings and symmetry vertical.",
    kicker: "Twill · failing validation",
    badge: "Failed",
    tone: "error",
    blurb: "Pattern validation fails with coordinate-level symmetry findings; no draft is made.",
    wash: "peach",
  },
  {
    key: "unsupported-waffle",
    designId: "dsg_demo_unsupported_waffle",
    name: "Unsupported waffle example",
    prompt: "Weave a waffle weave bath towel in cream cotton.",
    kicker: "Waffle · outside R1 registry",
    badge: "Unsupported",
    tone: "warn",
    blurb: "The interpreter refuses to invent a structure and lists the supported families.",
    wash: "lavender",
  },
  {
    key: "clarify",
    designId: "dsg_demo_clarify",
    name: "Needs clarification example",
    prompt: "Make me something nice.",
    kicker: "Ambiguous request",
    badge: "Clarify",
    tone: "warn",
    blurb: "The pipeline stops and asks which structure to weave instead of guessing.",
    wash: "powder",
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
    hint: "fails validation",
    kind: "edge",
  },
  {
    id: "unsupported-waffle",
    label: "Unsupported waffle",
    prompt: DEMO_ENTRIES[6].prompt,
    hint: "outside registry",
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
