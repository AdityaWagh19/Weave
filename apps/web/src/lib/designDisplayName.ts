import { isRecord } from "./matrix";

export interface DisplayNameInput {
  /** A curated sample name or a saved design name. */
  name?: string | null;
  /** The brief, when available. */
  prompt?: string | null;
  /** A design spec object from a run, when available. */
  designSpec?: unknown;
  /** The run status, used for plain fallbacks when no product can be named. */
  status?: string | null;
  /** Optional fallback when nothing useful can be derived. */
  fallback?: string;
}

const PROMPT_START =
  /^(design|make|weave|create|build|i(?:'m| am| want| need| would like)|please|a |an |the )/i;
const GENERIC_NAMES = new Set(["untitled design", "untitled", "new design"]);
const PRODUCT_STOPWORDS =
  /^(make|weave|design|create|build|something|anything|nice|please|very|really|simple|i)\b/i;
const PRODUCT_RE = /^([a-z][a-z -]{1,24}?)(?=\s+(?:in|with|using|from|made|for)\b|[,.]|$)/i;
const STRUCTURE_RE = /\b((?:\d+\/\d+\s+)?(?:twill|herringbone|satin|basket|diamond|plain(?:\s+weave)?))\b/i;

function titleCase(value: string): string {
  const cleaned = value.trim().replace(/\s+/g, " ");
  if (!cleaned) return "";
  return cleaned.replace(/^./, (char) => char.toUpperCase());
}

function stripPromptLead(value: string): string {
  return value
    .replace(/^\s*(please\s+)?(design|make|weave|create|build)\s+(me\s+)?(a|an|the)\s+/i, "")
    .replace(/^\s*i(?:'m| am)\s+(making|weaving|designing)\s+(a|an|the)?\s*/i, "")
    .replace(/^\s*i\s+(want|need|would like)\s+(a|an|the)?\s*/i, "")
    .trim();
}

function shortStructure(spec: unknown): string | null {
  if (!isRecord(spec)) return null;
  const structure = typeof spec.structure === "string" ? spec.structure.trim() : "";
  if (!structure) return null;
  const variant = typeof spec.variant === "string" ? spec.variant.trim() : "";
  if (structure === "plain") return "Plain weave";
  const label = titleCase(structure.replace(/_/g, " "));
  return variant && variant !== structure ? `${variant} ${label.toLowerCase()}` : label;
}

function structureFromPrompt(prompt: string): string | null {
  const match = prompt.match(STRUCTURE_RE);
  return match ? titleCase(match[1].replace(/\s+/g, " ")) : null;
}

function productFromPrompt(prompt: string): string | null {
  const stripped = stripPromptLead(prompt);
  const match = stripped.match(PRODUCT_RE);
  if (!match) return null;
  const product = titleCase(match[1]);
  if (!product || PRODUCT_STOPWORDS.test(product)) return null;
  return product;
}

function joinProductStructure(product: string, structure: string | null): string {
  if (structure && !product.toLowerCase().includes(structure.toLowerCase())) {
    return `${product} · ${structure}`;
  }
  return product;
}

function productFromSpec(spec: unknown): string | null {
  if (!isRecord(spec)) return null;
  const application = isRecord(spec.application) ? spec.application : null;
  const product = application && typeof application.product === "string" ? application.product.trim() : "";
  return product ? titleCase(product) : null;
}

function looksLikePrompt(value: string): boolean {
  const trimmed = value.trim();
  return trimmed.length > 42 || PROMPT_START.test(trimmed);
}

function statusFallback(status: string | null | undefined, fallback: string): string {
  const value = (status ?? "").trim().toLowerCase();
  if (value === "clarify") return "Details needed";
  if (value === "unsupported") return "Unsupported brief";
  if (value === "failed" || value === "invalid") return "Needs changes";
  return fallback;
}

/**
 * A short, human-friendly name for a design or run.
 *
 * Order of preference:
 * 1. Product (+ short structure) from the design spec.
 * 2. A curated saved name that is not prompt-like.
 * 3. Product (+ structure) parsed from the brief.
 * 4. A plain outcome fallback. Raw prompts are never shown as titles.
 */
export function designDisplayName(input: DisplayNameInput | string): string {
  const values: DisplayNameInput = typeof input === "string" ? { name: input } : input;
  const fallback = values.fallback?.trim() || "Untitled design";
  const prompt = values.prompt?.trim() ?? "";
  const rawName = values.name?.trim() ?? "";
  const specProduct = productFromSpec(values.designSpec);
  const specStructure = shortStructure(values.designSpec);

  if (specProduct) return joinProductStructure(specProduct, specStructure);

  if (rawName && !looksLikePrompt(rawName) && !GENERIC_NAMES.has(rawName.toLowerCase())) {
    return rawName;
  }

  const promptProduct = productFromPrompt(prompt || rawName);
  if (promptProduct) {
    const structure = specStructure ?? structureFromPrompt(prompt || rawName);
    return joinProductStructure(promptProduct, structure);
  }

  return statusFallback(values.status, fallback);
}
