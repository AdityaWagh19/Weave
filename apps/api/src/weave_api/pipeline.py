"""Compatibility shim exposing pipeline orchestration as ``pipeline``."""

from __future__ import annotations

from weave_api.orchestration import ACCEPTED_STATUSES, Orchestrator, guardrails_document

__all__ = ["ACCEPTED_STATUSES", "Orchestrator", "guardrails_document"]
