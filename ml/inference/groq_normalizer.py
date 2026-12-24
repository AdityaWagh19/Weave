# ruff: noqa: E501
"""Host-side Groq query normalizer for WEAVE P6 creative-prompt experiments.

This module is a *backend* preprocessing stage, not a UI layer. It rewrites a
synthetic user prompt into a compact canonical WEAVE field-list prompt before
the existing local SLM/gateway/deterministic-emitter pipeline runs.

Safety and privacy:
- Only explicitly synthetic/assistant-authored datasets are accepted; any row
  flagged ``human_authored`` or ``human_reviewed`` is refused.
- The API key is read from ``GROQ_API_KEY`` or ``--api-key-file`` and is never
  logged, written to output artifacts, or uploaded to Colab.
- Guardrails verify JSON shape, length, and preservation of explicit numbers,
  hex colours, and quoted text. Any failure falls back to the original prompt.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
for _package in ("domain", "dsl", "compiler", "language"):
    _path = str(REPO_ROOT / "packages" / _package / "src")
    if _path not in sys.path:
        sys.path.insert(0, _path)

from weave_language.model_contract import extract_json_object  # noqa: E402

FRONTEND_PROMPT_VERSION = "weave-groq-query-normalizer-1.0"
FRONTEND_ARTIFACT_SCHEMA_VERSION = 1
GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
MAX_NORMALIZED_PROMPT_CHARS = 3800

_HEX_RE = re.compile(r"#[0-9A-Fa-f]{6}")
_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
_QUOTED_RE = re.compile(r'"([^"\n]{2,})"')

NORMALIZER_SYSTEM_PROMPT = """You are the WEAVE query normalizer, a backend preprocessor for a tiny local DesignSpec extraction model.

Rewrite the user's weaving brief as a compact canonical WEAVE field-list prompt. Do not output a DesignSpec JSON object or DSL source. Output only the JSON envelope requested below.

Rules:
- Preserve every explicit value exactly: numbers, units, dimensions, repeat, coordinates, colours/hex codes, IDs, labels, quoted text, motif rows/palettes, construction details, constraints, application fields and update previous/change/final clauses.
- Do not invent, omit, rename, resolve conflicts or change an explicit value. Preserve clarification, conflict and unsupported cues; do not invent unsupported items.
- Output must start with `Weave brief fields: ` followed by semicolon-separated `key=value` entries only.
- If the brief already contains explicit `key=value` entries (including bullet lists), preserve every key and value EXACTLY; only normalize punctuation into the semicolon field-list form. Never rename keys.
- Allowed keys only (use literally, with numeric indexes for plural collections):
  structure, variant, repeat.warp, repeat.weft, dimensions.warp, dimensions.weft,
  parameters.block|direction|face|move|step|warp_over|weft_over,
  yarn_systems.warp|weft.system|material|colours|colour_repeat|repeat_sequence|density.amount|density.unit,
  colourways[i].id|warp|weft,
  motifs[i].id|kind|width|height|effect|rows|palette.<key>|cell|period|margin|direction,
  panels[i].id|label|motif|colourway|tile|region.x|region.y|region.width|region.height,
  construction.finish|join|layers|notes,
  physical_dimensions.width_cm|length_cm,
  application.product|use|style,
  constraints.max_float_warp|max_float_weft|max_shafts|max_treadles|require_periodic_repeat|symmetry,
  transformations[i].operation|value|value.warp|value.weft,
  loom_target.profile|shafts|treadles|max_picks|max_repeat.warp|max_repeat.weft|heddle_capacity|reed_width_cm|supports_direct_lift_plan|supports_treadle_tie_up,
  clarifications[i].field|question|reason|candidates,
  unsupported[i].item|reason|supported,
  notes, design_id, clarification_cue, status, scene, previous_prompt, update_patch, refinement.
- Never use keys like `motif[...]`, `pattern.*`, `colourway.*`, `colourways[...].warp.colours` or other unlisted keys.
- Domain mapping when brief is prose:
  * frozen structures: plain, twill, satin, basket, diamond, herringbone; put explicit weave ratio/variant in variant (e.g. "plain-weave (variant plain)" -> structure=plain; variant=plain; "2/2 twill" -> structure=twill; variant=2/2; "8-end satin" -> structure=satin; variant=8-end). If ambiguous, preserve wording.
  * "application: product X, use Y, style Z" -> application.product="X"; application.use="Y"; application.style="Z" (the words product/use/style are keys, never part of values).
  * "motif <id>, kind K, width W, height H, ..." -> motifs[0].id=<id>; motifs[0].kind=K; motifs[0].width=W; motifs[0].height=H; ... (use motifs plural; id value is the motif name).
  * "colourway <id> and warp [...] and weft [...]" -> colourways[0].id=<id>; colourways[0].warp=[...]; colourways[0].weft=[...].
  * "warp yarn: material M, density N unit" -> yarn_systems.warp.material=M; yarn_systems.warp.density.amount=N; yarn_systems.warp.density.unit=unit (same for weft).
  * "panel <id>, region x=.. y=.. width=.. height=.., motif <id>, colourway <id>, tile bool, label \"...\"" -> panels[0].id=<id>; panels[0].region.x=..; ...; panels[0].motif=<id>; panels[0].colourway=<id>; panels[0].tile=bool; panels[0].label="...".
- Quote string values containing spaces (e.g. application.product="exhibition cloth"); leave numbers and lists unquoted; lowercase hex colour codes.
- Keep the normalized prompt under 3800 characters, on one line.

Return ONE JSON object only:
{"normalized_prompt": "Weave brief fields: ...", "status_hint": "ok" | "clarify" | "unsupported" | "unknown", "notes": "short notes"}
"""


class GroqRequestError(RuntimeError):
    """Raised when the Groq API request fails after retries."""


@dataclass(frozen=True)
class GroqConfig:
    api_key: str = ""
    model: str = DEFAULT_GROQ_MODEL
    endpoint: str = GROQ_CHAT_COMPLETIONS_URL
    timeout_seconds: float = 90.0
    max_retries: int = 8
    reasoning_effort: str = "low"
    use_json_format: bool = True

    def __post_init__(self) -> None:
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if self.max_retries < 0:
            raise ValueError("max_retries must be non-negative")


class GroqKeyPool:
    """Thread-safe round-robin key pool with per-key rate-limit cooldowns."""

    def __init__(self, keys: list[str]) -> None:
        unique = list(dict.fromkeys(key.strip() for key in keys if key.strip()))
        if not unique:
            raise ValueError("at least one Groq API key is required")
        self._keys = unique
        self._cooldown_until = [0.0 for _ in unique]
        self._next_index = 0
        self._lock = threading.Lock()

    @property
    def size(self) -> int:
        return len(self._keys)

    def acquire(self) -> tuple[int, str]:
        while True:
            with self._lock:
                now = time.monotonic()
                count = len(self._keys)
                for offset in range(count):
                    index = (self._next_index + offset) % count
                    if self._cooldown_until[index] <= now:
                        self._next_index = (index + 1) % count
                        return index, self._keys[index]
                wait_seconds = min(
                    max(0.05, value - now) for value in self._cooldown_until
                )
            time.sleep(min(wait_seconds, 30.0))

    def penalize(self, index: int, wait_seconds: float) -> None:
        with self._lock:
            self._cooldown_until[index] = max(
                self._cooldown_until[index],
                time.monotonic() + max(0.0, wait_seconds),
            )


Transport = Callable[[dict[str, Any], dict[str, str], float], str]


def _default_transport(
    payload: dict[str, Any], headers: dict[str, str], timeout: float
) -> str:
    request = urllib.request.Request(
        headers["endpoint"],
        data=json.dumps(payload).encode("utf-8"),
        headers={key: value for key, value in headers.items() if key != "endpoint"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as error:
        reason = error.read().decode("utf-8", errors="replace")[:400]
        raise GroqRequestError(
            f"HTTP {error.code}: {reason or error.reason}"
        ) from error
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise GroqRequestError(f"{type(error).__name__}: {error}") from error
    try:
        data = json.loads(body)
        return str(data["choices"][0]["message"]["content"])
    except (ValueError, KeyError, IndexError, TypeError) as error:
        raise GroqRequestError("malformed Groq response envelope") from error


def parse_normalizer_response(content: str) -> dict[str, Any]:
    """Extract and validate the normalizer JSON envelope."""
    parsed = extract_json_object(content)
    if parsed is None:
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError:
            parsed = None
    if not isinstance(parsed, Mapping):
        raise ValueError("normalizer response is not a JSON object")
    normalized = parsed.get("normalized_prompt")
    if not isinstance(normalized, str):
        raise ValueError("normalized_prompt must be a string")
    status_hint = parsed.get("status_hint", "unknown")
    if status_hint not in {"ok", "clarify", "unsupported", "unknown"}:
        status_hint = "unknown"
    notes = parsed.get("notes", "")
    if not isinstance(notes, str):
        notes = str(notes)
    normalized = rewrite_escaped_quotes(str(normalized))
    return {
        "normalized_prompt": normalized.strip(),
        "status_hint": status_hint,
        "notes": notes[:500],
    }


def rewrite_escaped_quotes(text: str) -> str:
    """Repair double-escaped quote delimiters sometimes produced in JSON text."""
    return text.replace('\\"', '"')


def lowercase_hex_colours(text: str) -> str:
    return _HEX_RE.sub(lambda match: match.group(0).lower(), text)


_IDENTIFIER_RE = re.compile(r"\b[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+\b")
_LIST_VALUE_KEY_RE = re.compile(
    r"(?:colourways\[\d+\]\.(?:warp|weft)|"
    r"yarn_systems\.(?:warp|weft)\.(?:colours|colour_repeat|repeat_sequence)|"
    r"motifs\[\d+\]\.rows|unsupported\[\d+\]\.supported|"
    r"clarifications\[\d+\]\.candidates)"
)
_ALLOWED_KEY_PATTERNS = tuple(
    re.compile(pattern)
    for pattern in (
        r"structure",
        r"variant",
        r"repeat\.(warp|weft)",
        r"dimensions\.(warp|weft)",
        r"parameters\.(block|direction|face|move|step|warp_over|weft_over)",
        r"yarn_systems\.(warp|weft)\.(system|material|colours|colour_repeat|repeat_sequence|density\.amount|density\.unit)",
        r"colourways\[\d+\]\.(id|warp|weft)",
        r"motifs\[\d+\]\.(id|kind|width|height|effect|rows|cell|period|margin|direction|palette\.[A-Za-z0-9_]+)",
        r"panels\[\d+\]\.(id|label|motif|colourway|tile|region\.(x|y|width|height))",
        r"construction\.(finish|join|layers|notes)",
        r"physical_dimensions\.(width_cm|length_cm)",
        r"application\.(product|use|style)",
        r"constraints\.(max_float_warp|max_float_weft|max_shafts|max_treadles|require_periodic_repeat|symmetry)",
        r"transformations\[\d+\]\.(operation|value|value\.warp|value\.weft)",
        r"loom_target\.(profile|shafts|treadles|max_picks|max_repeat\.(warp|weft)|heddle_capacity|reed_width_cm|supports_direct_lift_plan|supports_treadle_tie_up)",
        r"clarifications\[\d+\]\.(field|question|reason|candidates)",
        r"unsupported\[\d+\]\.(item|reason|supported)",
        r"notes",
        r"design_id",
        r"clarification_cue",
        r"status",
        r"scene",
        r"previous_prompt",
        r"update_patch",
        r"refinement",
    )
)


def _split_field_list(normalized_prompt: str) -> list[str] | None:
    prefix = "Weave brief fields:"
    if not normalized_prompt.startswith(prefix):
        return None
    body = normalized_prompt[len(prefix) :].strip()
    if not body:
        return None
    parts: list[str] = []
    current: list[str] = []
    in_quote = False
    escaped = False
    for char in body:
        if escaped:
            current.append(char)
            escaped = False
            continue
        if char == "\\":
            current.append(char)
            escaped = True
            continue
        if char == '"':
            in_quote = not in_quote
            current.append(char)
            continue
        if char == ";" and not in_quote:
            part = "".join(current).strip()
            if part:
                parts.append(part)
            current = []
            continue
        current.append(char)
    if in_quote:
        return None
    tail = "".join(current).strip()
    if tail:
        parts.append(tail)
    return parts if parts else None


def check_canonical_field_guardrails(
    original_prompt: str, normalized_prompt: str
) -> list[str]:
    """Validate canonical field-list syntax and preservation of explicit cues."""
    reasons: list[str] = []
    parts = _split_field_list(normalized_prompt)
    if parts is None:
        return ["normalized prompt must start with Weave brief fields: and use key=value entries"]
    keys: list[str] = []
    for part in parts:
        if "=" not in part:
            reasons.append(f"entry lacks '=': {part[:40]!r}")
            continue
        key, value = part.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not value:
            reasons.append(f"empty value for {key!r}")
            continue
        if not any(pattern.fullmatch(key) for pattern in _ALLOWED_KEY_PATTERNS):
            reasons.append(f"unlisted key {key!r}")
            continue
        keys.append(key)
        lowered = value.lower()
        if key == "structure" and lowered not in {
            "plain",
            "twill",
            "satin",
            "basket",
            "diamond",
            "herringbone",
        }:
            reasons.append(f"non-canonical structure value {value!r}")
        if key == "status" and lowered not in {"ok", "clarify", "unsupported"}:
            reasons.append(f"invalid status value {value!r}")
        if _LIST_VALUE_KEY_RE.fullmatch(key) and not (
            value.startswith("[") and value.endswith("]")
        ):
            reasons.append(f"{key} must be a bracketed list")
        if key.startswith("application.") and lowered.strip('"').startswith(
            ("product ", "use ", "style ")
        ):
            reasons.append(f"application value includes label: {value!r}")
        has_space = any(char.isspace() for char in value)
        quoted = len(value) >= 2 and value.startswith('"') and value.endswith('"')
        if has_space and not quoted and not value.startswith("["):
            reasons.append(f"unquoted value with spaces for {key!r}")
    if reasons:
        return reasons
    original_identifiers = sorted(set(_IDENTIFIER_RE.findall(original_prompt)))
    missing_identifiers = [
        token for token in original_identifiers if token not in normalized_prompt
    ]
    if missing_identifiers:
        reasons.append(
            "missing identifiers: " + ", ".join(missing_identifiers[:6])
        )
    checks = (
        (r"\bapplication\b", ("application.product", "application.use", "application.style"), "application"),
        (r"\bcolourway", ("colourways[",), "colourways"),
        (r"\bmotif", ("motifs[",), "motifs"),
        (r"\bpanel", ("panels[",), "panels"),
        (r"\bconstruction\b", ("construction.",), "construction"),
        (r"physical_dimensions|cm wide|cm long", ("physical_dimensions.",), "physical_dimensions"),
        (r"\byarn\b", ("yarn_systems.",), "yarn_systems"),
        (r"\btransform", ("transformations[",), "transformations"),
        (r"\bloom_target\b", ("loom_target.",), "loom_target"),
        (r"\bconstraint", ("constraints.",), "constraints"),
    )
    for pattern, prefixes, label in checks:
        if re.search(pattern, original_prompt, re.IGNORECASE) and not any(
            key.startswith(prefixes) for key in keys
        ):
            reasons.append(f"missing {label} fields")
    return reasons


def check_preservation_guardrails(
    original_prompt: str, normalized_prompt: str
) -> list[str]:
    """Deterministically reject normalized prompts that drop explicit details."""
    reasons: list[str] = []
    if not normalized_prompt.strip():
        return ["empty normalized_prompt"]
    if len(normalized_prompt) > MAX_NORMALIZED_PROMPT_CHARS:
        reasons.append(
            f"normalized_prompt exceeds {MAX_NORMALIZED_PROMPT_CHARS} chars"
        )
    normalized_lower = normalized_prompt.lower()
    original_hex = sorted({value.lower() for value in _HEX_RE.findall(original_prompt)})
    missing_hex = [value for value in original_hex if value not in normalized_lower]
    if missing_hex:
        reasons.append("missing hex colours: " + ", ".join(missing_hex[:8]))
    original_numbers = sorted(set(_NUMBER_RE.findall(original_prompt)))
    missing_numbers = [
        value for value in original_numbers if value not in normalized_prompt
    ]
    if missing_numbers:
        reasons.append("missing numeric tokens: " + ", ".join(missing_numbers[:8]))
    original_quoted = sorted(
        {
            value
            for value in _QUOTED_RE.findall(original_prompt)
            if value.strip() and len(value) >= 2
        }
    )
    missing_quoted = [
        value for value in original_quoted if value not in normalized_prompt
    ]
    if missing_quoted:
        reasons.append(
            "missing quoted text: "
            + ", ".join(repr(value) for value in missing_quoted[:4])
        )
    return reasons


class GroqNormalizer:
    """Call Groq to normalize prompts with deterministic guardrails and fallback."""

    def __init__(
        self,
        config: GroqConfig,
        *,
        transport: Transport | None = None,
        api_keys: list[str] | None = None,
    ) -> None:
        self.config = config
        keys = list(api_keys) if api_keys is not None else [config.api_key]
        self._key_pool = GroqKeyPool(keys)
        self._transport = transport or _default_transport

    def _call(self, prompt: str) -> tuple[str, float]:
        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": NORMALIZER_SYSTEM_PROMPT},
                {"role": "user", "content": "User brief:\n" + prompt},
            ],
            "temperature": 0,
        }
        if self.config.use_json_format:
            payload["response_format"] = {"type": "json_object"}
        if self.config.reasoning_effort:
            payload["reasoning_effort"] = self.config.reasoning_effort
        last_error: Exception | None = None
        api_elapsed = 0.0
        for attempt in range(self.config.max_retries + 1):
            key_index, api_key = self._key_pool.acquire()
            headers = {
                "endpoint": self.config.endpoint,
                "Authorization": "Bearer " + api_key,
                "User-Agent": BROWSER_USER_AGENT,
                "Content-Type": "application/json",
                "Accept": "application/json",
            }
            request_started = time.perf_counter()
            try:
                content = self._transport(
                    payload, headers, self.config.timeout_seconds
                )
                return content, api_elapsed + (
                    time.perf_counter() - request_started
                )
            except GroqRequestError as error:
                api_elapsed += time.perf_counter() - request_started
                last_error = error
                text = str(error).lower()
                if "http 429" in text:
                    wait_seconds = 8.0
                    retry_match = re.search(
                        r"try again in (?:(\d+)h)?(?:(\d+)m)?([0-9.]+)s",
                        text,
                    )
                    if retry_match:
                        hours = int(retry_match.group(1) or 0)
                        minutes = int(retry_match.group(2) or 0)
                        seconds = float(retry_match.group(3))
                        wait_seconds = hours * 3600 + minutes * 60 + seconds + 1.0
                    self._key_pool.penalize(
                        key_index, min(7200.0, max(1.0, wait_seconds))
                    )
                    continue
                transient = any(
                    token in text
                    for token in ("http 500", "http 502", "http 503", "http 504")
                ) or "timeout" in text or "urlopen" in text or "connection" in text
                if not transient or attempt >= self.config.max_retries:
                    break
                time.sleep(min(30.0, 2.0 * (2**attempt)))
        raise GroqRequestError(str(last_error) if last_error else "Groq call failed")

    def normalize(self, prompt: str, *, record_id: str = "") -> dict[str, Any]:
        if should_skip_normalization(prompt):
            return {
                "record_id": record_id,
                "normalized_prompt": prompt,
                "status_hint": "unknown",
                "notes": "deterministic passthrough",
                "guardrail_status": "passthrough",
                "guardrail_reasons": [
                    "already-structured or long prompt passed through unchanged"
                ],
                "used_original_prompt": True,
                "frontend_latency_s": 0.0,
                "model": self.config.model,
                "frontend_prompt_version": FRONTEND_PROMPT_VERSION,
            }
        started = time.perf_counter()
        reasons: list[str] = []
        status_hint = "unknown"
        notes = ""
        normalized_prompt = prompt
        guardrail_status = "fallback"
        api_elapsed = 0.0
        try:
            content, api_elapsed = self._call(prompt)
            parsed = parse_normalizer_response(content)
            candidate = lowercase_hex_colours(parsed["normalized_prompt"])
            status_hint = str(parsed["status_hint"])
            notes = str(parsed["notes"])
            reasons = check_preservation_guardrails(prompt, candidate)
            if not reasons:
                reasons = check_canonical_field_guardrails(prompt, candidate)
            if reasons:
                guardrail_status = "fallback"
            else:
                guardrail_status = "ok"
                normalized_prompt = candidate
        except (GroqRequestError, ValueError) as error:
            guardrail_status = "error"
            reasons = [f"{type(error).__name__}: {str(error)[:300]}"]
            api_elapsed = time.perf_counter() - started
        latency = round(api_elapsed, 4)
        return {
            "record_id": record_id,
            "normalized_prompt": normalized_prompt,
            "status_hint": status_hint,
            "notes": notes,
            "guardrail_status": guardrail_status,
            "guardrail_reasons": reasons,
            "used_original_prompt": guardrail_status != "ok",
            "frontend_latency_s": latency,
            "model": self.config.model,
            "frontend_prompt_version": FRONTEND_PROMPT_VERSION,
        }


def should_skip_normalization(prompt: str) -> bool:
    """Pass through already-structured or very long prompts unchanged."""
    stripped = prompt.strip()
    if len(stripped) > 2000:
        return True
    if stripped.startswith(("Diagnostic field list:", "Weave brief fields:")):
        return True
    tokens = re.findall(
        r"(?<![A-Za-z0-9_])[A-Za-z_][A-Za-z0-9_.\[\]]*=", stripped
    )
    return len(tokens) >= 6


def _load_dataset_rows(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                row = json.loads(stripped)
            except json.JSONDecodeError as error:
                raise SystemExit(
                    f"{path}:{line_number}: invalid JSON: {error}"
                ) from error
            if not isinstance(row, dict):
                raise SystemExit(f"{path}:{line_number}: row must be an object")
            provenance = row.get("provenance")
            if isinstance(provenance, Mapping) and (
                provenance.get("human_authored") is True
                or provenance.get("human_reviewed") is True
            ):
                raise SystemExit(
                    "refusing to send human-authored or human-reviewed data to Groq"
                )
            rows.append(row)
    return rows


def _load_existing(output: Path) -> dict[str, dict[str, Any]]:
    if not output.is_file():
        return {}
    try:
        payload = json.loads(output.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    records = payload.get("records") if isinstance(payload, dict) else None
    if not isinstance(records, list):
        return {}
    existing: dict[str, dict[str, Any]] = {}
    for record in records:
        if isinstance(record, Mapping) and isinstance(record.get("record_id"), str):
            existing[record["record_id"]] = dict(record)
    return existing


def _load_api_keys(path: Path | None, key_dir: Path | None = None) -> list[str]:
    keys: list[str] = []
    if path is not None:
        value = path.read_text(encoding="utf-8").strip()
        if value:
            keys.append(value)
    if key_dir is not None:
        if not key_dir.is_dir():
            raise SystemExit(f"Groq key directory not found: {key_dir}")
        for key_path in sorted(key_dir.glob("*.txt")):
            value = key_path.read_text(encoding="utf-8").strip()
            if value:
                keys.append(value)
    if not keys:
        env_value = os.environ.get("GROQ_API_KEY", "").strip()
        if env_value:
            keys.append(env_value)
    unique = list(dict.fromkeys(keys))
    if not unique:
        raise SystemExit(
            "Groq API key missing: set GROQ_API_KEY, pass --api-key-file "
            "or --api-key-dir"
        )
    return unique


def run_normalization(
    *,
    dataset_path: Path,
    output_path: Path,
    config: GroqConfig,
    limit: int = 0,
    workers: int = 4,
    delay_seconds: float = 0.0,
    api_keys: list[str] | None = None,
    transport: Transport | None = None,
) -> dict[str, Any]:
    """Normalize a synthetic dataset and write a resumable frontend artifact."""
    rows = _load_dataset_rows(dataset_path)
    if limit > 0:
        rows = rows[:limit]
    existing = _load_existing(output_path)
    normalizer = GroqNormalizer(
        config, transport=transport, api_keys=api_keys
    )
    todo: list[tuple[int, dict[str, Any], str]] = []
    results: dict[int, dict[str, Any]] = {}
    for index, row in enumerate(rows):
        record_id = str(row.get("record_id") or "")
        prompt = row.get("prompt")
        if not record_id or not isinstance(prompt, str) or not prompt.strip():
            raise SystemExit(f"dataset row {index + 1} lacks record_id/prompt")
        prompt_sha = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        prior = existing.get(record_id)
        if (
            prior is not None
            and prior.get("original_prompt_sha256") == prompt_sha
            and prior.get("model") == config.model
            and prior.get("frontend_prompt_version") == FRONTEND_PROMPT_VERSION
            and prior.get("guardrail_status") in {"ok", "fallback", "passthrough"}
        ):
            results[index] = prior
            continue
        todo.append((index, row, prompt_sha))

    lock = threading.Lock()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    def flush() -> None:
        ordered = [results[i] for i in sorted(results)]
        payload = {
            "schema_version": FRONTEND_ARTIFACT_SCHEMA_VERSION,
            "frontend_prompt_version": FRONTEND_PROMPT_VERSION,
            "model": config.model,
            "records": ordered,
        }
        temp = output_path.with_name(output_path.name + ".tmp")
        temp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        temp.replace(output_path)

    with lock:
        flush()

    def task(item: tuple[int, dict[str, Any], str]) -> tuple[int, dict[str, Any]]:
        index, row, prompt_sha = item
        record_id = str(row["record_id"])
        prompt = str(row["prompt"])
        if delay_seconds > 0:
            time.sleep(delay_seconds)
        record = normalizer.normalize(prompt, record_id=record_id)
        record["original_prompt_sha256"] = prompt_sha
        return index, record

    completed = len(results)
    if todo:
        with concurrent.futures.ThreadPoolExecutor(
            max_workers=max(1, workers)
        ) as executor:
            futures = [executor.submit(task, item) for item in todo]
            for future in concurrent.futures.as_completed(futures):
                index, record = future.result()
                with lock:
                    results[index] = record
                    completed += 1
                    if completed % 10 == 0 or completed == len(rows):
                        flush()
                        ok = sum(
                            1
                            for item in results.values()
                            if item.get("guardrail_status") == "ok"
                        )
                        print(
                            f"[groq-normalizer] {completed}/{len(rows)} "
                            f"ok={ok}",
                            flush=True,
                        )
        with lock:
            flush()
    records = [results[i] for i in sorted(results)]
    return {
        "schema_version": FRONTEND_ARTIFACT_SCHEMA_VERSION,
        "frontend_prompt_version": FRONTEND_PROMPT_VERSION,
        "model": config.model,
        "records": records,
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--model", default=DEFAULT_GROQ_MODEL)
    parser.add_argument("--base-url", default=GROQ_CHAT_COMPLETIONS_URL)
    parser.add_argument("--api-key-file", type=Path, default=None)
    parser.add_argument("--api-key-dir", type=Path, default=None)
    parser.add_argument("--no-json-format", action="store_true")
    parser.add_argument("--no-reasoning-effort", action="store_true")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--delay-seconds", type=float, default=0.0)
    parser.add_argument("--timeout-seconds", type=float, default=90.0)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    keys = _load_api_keys(args.api_key_file, args.api_key_dir)
    config = GroqConfig(
        api_key=keys[0],
        model=args.model,
        endpoint=args.base_url,
        timeout_seconds=args.timeout_seconds,
        reasoning_effort="" if args.no_reasoning_effort else "low",
        use_json_format=not args.no_json_format,
    )
    payload = run_normalization(
        dataset_path=args.dataset,
        output_path=args.output,
        config=config,
        limit=args.limit,
        workers=args.workers,
        delay_seconds=args.delay_seconds,
        api_keys=keys,
    )
    records = payload["records"]
    ok = sum(1 for record in records if record.get("guardrail_status") == "ok")
    print(
        json.dumps(
            {
                "output": str(args.output),
                "records": len(records),
                "guardrail_ok": ok,
                "guardrail_fallback": len(records) - ok,
                "model": config.model,
                "api_key_count": len(keys),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
