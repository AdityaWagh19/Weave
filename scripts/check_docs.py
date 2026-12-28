"""Validate Markdown links, code fences and decision references.

This is intentionally dependency-free so CI can run it before any install.
Canonical documentation lives in README.md plus the eight numbered files in
docs/; historical pre-consolidation docs are preserved in git tag v0.1.0-rc1.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARKDOWN = sorted(
    [
        *ROOT.glob("*.md"),
        *ROOT.glob("docs/**/*.md"),
        *ROOT.glob("apps/*/README.md"),
        ROOT / "ml" / "README.md",
        *ROOT.glob("plans/**/*.md"),
    ]
)
DECISION_MARKDOWN = sorted([*ROOT.glob("*.md"), *ROOT.glob("docs/*.md")])
CANONICAL_DOCS = (
    "01-project-overview.md",
    "02-architecture.md",
    "03-implementation-review.md",
    "04-language-and-compiler.md",
    "05-evaluation-and-testing.md",
    "06-operations-and-reproducibility.md",
    "07-security-and-privacy.md",
    "08-release-and-demo.md",
)
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
FENCE_RE = re.compile(r"^\s*```", re.MULTILINE)
DECISION_RE = re.compile(r"^### (D-\d+)", re.MULTILINE)
QUESTION_RE = re.compile(r"^\| (Q-\d+) \|", re.MULTILINE)
REFERENCE_RE = re.compile(r"\b[DQ]-\d+\b")


def _check_links() -> list[str]:
    issues: list[str] = []
    for path in MARKDOWN:
        text = path.read_text(encoding="utf-8")
        for match in LINK_RE.finditer(text):
            target = match.group(1).split("#", maxsplit=1)[0]
            if not target or re.match(r"^[a-z]+:", target):
                continue
            resolved = (path.parent / target).resolve()
            if not resolved.exists():
                issues.append(f"BROKEN LINK {path.relative_to(ROOT)} -> {target}")
    return issues


def _check_fences() -> list[str]:
    issues: list[str] = []
    for path in MARKDOWN:
        text = path.read_text(encoding="utf-8")
        count = len(FENCE_RE.findall(text))
        if count % 2:
            issues.append(f"UNBALANCED FENCE {path.relative_to(ROOT)} ({count})")
    return issues


def _check_canonical_docs() -> list[str]:
    return [
        f"MISSING CANONICAL DOC docs/{name}"
        for name in CANONICAL_DOCS
        if not (ROOT / "docs" / name).exists()
    ]


def _check_decisions() -> list[str]:
    defined: set[str] = set()
    for path in sorted((ROOT / "docs").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        defined.update(DECISION_RE.findall(text))
        defined.update(QUESTION_RE.findall(text))
    issues: list[str] = []
    expected = {f"D-{index:02d}" for index in range(1, 23)}
    missing = sorted(expected - defined)
    if missing:
        issues.append(f"MISSING DECISIONS {', '.join(missing)}")
    referenced: set[str] = set()
    for path in DECISION_MARKDOWN:
        referenced.update(REFERENCE_RE.findall(path.read_text(encoding="utf-8")))
    issues.extend(f"UNDEFINED DECISION {item}" for item in sorted(referenced - defined))
    return issues


def main() -> int:
    issues = [
        *_check_canonical_docs(),
        *_check_links(),
        *_check_fences(),
        *_check_decisions(),
    ]
    print(f"checked {len(MARKDOWN)} Markdown files")
    if issues:
        print("\n".join(issues))
        return 1
    print("links, fences, canonical docs and decision references are consistent")
    return 0


if __name__ == "__main__":
    sys.exit(main())
