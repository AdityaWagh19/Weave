/** Colour helpers for swatches, matrix glyph contrast and the woven preview. */

const NAMED_COLOURS: Record<string, string> = {
  navy: "#000080",
  cream: "#fffdd0",
  sage: "#9caf88",
  oat: "#e8dcc0",
  stone: "#b7ada1",
  charcoal: "#3b3d41",
  indigo: "#4b0082",
  ecru: "#f0e6d2",
  rust: "#b7410e",
  ochre: "#cc7722",
  gold: "#d4a017",
  mustard: "#e1ad01",
  terracotta: "#c96f4a",
  coral: "#ff7f50",
  teal: "#008080",
  forest: "#228b22",
  olive: "#808000",
  plum: "#8e4585",
  wine: "#722f37",
  rose: "#e8909c",
  blush: "#f4c2c2",
  sky: "#87ceeb",
  sand: "#e3cfa8",
  slate: "#708090",
  silver: "#c0c0c0",
  white: "#ffffff",
  black: "#000000",
  grey: "#808080",
  gray: "#808080",
  lavender: "#e6e6fa",
  burgundy: "#800020",
  emerald: "#50c878",
  ivory: "#fffff0",
  linen: "#faf0e6",
  camel: "#c19a6b",
  copper: "#b87333",
  denim: "#1560bd",
  moss: "#8a9a5b",
  amber: "#ffbf00",
};

function clamp01(value: number): number {
  return Math.min(1, Math.max(0, value));
}

function parseHex(value: string): [number, number, number] | null {
  const raw = value.trim().replace(/^#/, "");
  if (/^[0-9a-fA-F]{3}$/.test(raw)) {
    return [
      parseInt(raw[0] + raw[0], 16),
      parseInt(raw[1] + raw[1], 16),
      parseInt(raw[2] + raw[2], 16),
    ];
  }
  if (/^[0-9a-fA-F]{6}$/.test(raw)) {
    return [
      parseInt(raw.slice(0, 2), 16),
      parseInt(raw.slice(2, 4), 16),
      parseInt(raw.slice(4, 6), 16),
    ];
  }
  return null;
}

/** Resolve a named palette colour or hex/rgb()/hsl() string to a CSS colour. */
export function resolveCssColour(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const trimmed = value.trim();
  if (!trimmed) return null;
  const mapped = NAMED_COLOURS[trimmed.toLowerCase()];
  if (mapped) return mapped;
  if (parseHex(trimmed)) return trimmed;
  if (/^(rgb|rgba|hsl|hsla)\(/i.test(trimmed)) return trimmed;
  if (typeof CSS !== "undefined" && typeof CSS.supports === "function") {
    try {
      if (CSS.supports("color", trimmed)) return trimmed;
    } catch {
      /* ignore */
    }
  }
  return null;
}

export function relativeLuminance(colour: string | null | undefined): number {
  if (!colour) return 0.5;
  const hex = parseHex(colour) ?? parseHex(resolveCssColour(colour) ?? "");
  if (!hex) return 0.5;
  const [r, g, b] = hex.map((channel) => {
    const c = channel / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** Pick ink or white for legible glyphs over a background colour. */
export function inkFor(colour: string | null | undefined): string {
  return relativeLuminance(colour) > 0.45 ? "#181d27" : "#ffffff";
}

export function withAlpha(colour: string, alpha: number): string {
  const hex = parseHex(colour);
  if (!hex) return colour;
  return `rgba(${hex[0]}, ${hex[1]}, ${hex[2]}, ${clamp01(alpha)})`;
}

/** Mix a colour toward white (amount 0..1). */
export function lighten(colour: string, amount: number): string {
  const hex = parseHex(colour);
  if (!hex) return colour;
  const t = clamp01(amount);
  const mix = hex.map((channel) => Math.round(channel + (255 - channel) * t));
  return `#${mix.map((v) => v.toString(16).padStart(2, "0")).join("")}`;
}
