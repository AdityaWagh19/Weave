"""Uvicorn entry-point shim: ``uvicorn main:app`` from apps/api."""

from __future__ import annotations

import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from weave_api.main import app, create_app  # noqa: E402

__all__ = ["app", "create_app"]
