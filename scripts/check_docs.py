"""Validate Markdown links, code fences and decision references.

This is intentionally dependency-free so CI can run it before any install.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARKDOWN = sorted(
    [*ROOT.glob("*.md"), *ROOT.glob("docs/*.md"), *ROOT.glob("plans/*.md")]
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


def _check_decisions() -> list[str]:
    decisions_path = ROOT / "docs" / "decisions.md"
    if not decisions_path.exists():
        return ["MISSING docs/decisions.md"]
    decisions_text = decisions_path.read_text(encoding="utf-8")
    defined = set(DECISION_RE.findall(decisions_text)) | set(
        QUESTION_RE.findall(decisions_text)
    )
    referenced: set[str] = set()
    for path in MARKDOWN:
        referenced.update(REFERENCE_RE.findall(path.read_text(encoding="utf-8")))
    return [f"UNDEFINED DECISION {item}" for item in sorted(referenced - defined)]


def main() -> int:
    issues = [*_check_links(), *_check_fences(), *_check_decisions()]
    print(f"checked {len(MARKDOWN)} Markdown files")
    if issues:
        print("\n".join(issues))
        return 1
    print("links, fences and decision references are consistent")
    return 0


if __name__ == "__main__":
    sys.exit(main())
