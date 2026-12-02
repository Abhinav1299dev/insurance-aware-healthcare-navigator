"""Counters for the optional Claude steps, so a failing integration is visible.

Both LLM steps fall back to rules/templates when a call fails. Without these
counters a wrong key or parameter would look exactly like "LLM switched off".
The admin console reads them from GET /api/admin/llm."""

from __future__ import annotations

import copy
import threading
from datetime import UTC, datetime

STEPS = ("extract", "explain")
_lock = threading.Lock()


def _empty() -> dict:
    return {"ok": 0, "rejected": 0, "failed": 0, "last_error": None, "last_error_at": None}


_stats: dict[str, dict] = {s: _empty() for s in STEPS}


def record(step: str, outcome: str, error: str | None = None) -> None:
    """outcome: "ok" (LLM output used), "rejected" (output failed validation) or "failed" (no usable output)."""
    with _lock:
        s = _stats[step]
        s[outcome] += 1
        if error:
            s["last_error"] = error[:300]
            s["last_error_at"] = datetime.now(UTC).isoformat()


def snapshot() -> dict:
    with _lock:
        out = copy.deepcopy(_stats)
    for s in out.values():
        total = s["ok"] + s["rejected"] + s["failed"]
        s["calls"] = total
        s["fallback_rate"] = round((s["rejected"] + s["failed"]) / total, 4) if total else None
    return out


def reset() -> None:
    with _lock:
        for s in STEPS:
            _stats[s] = _empty()
