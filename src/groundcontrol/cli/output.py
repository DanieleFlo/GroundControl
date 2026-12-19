"""Machine-first JSON output helpers for the CLI."""

from __future__ import annotations

import json
import sys
from typing import Any

SCHEMA_VERSION = 1


def make_envelope(
    command: str,
    data: Any,
    *,
    ok: bool = True,
    warnings: list[dict[str, Any]] | None = None,
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a standard machine-first response envelope."""
    envelope: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "command": command,
        "ok": ok,
        "data": data,
    }
    if warnings:
        envelope["warnings"] = warnings
    if meta:
        envelope["meta"] = meta
    return envelope


def emit_json(payload: dict[str, Any], *, pretty: bool = False) -> None:
    """Write structured JSON to stdout without mixing human/log output."""
    if pretty:
        rendered = json.dumps(payload, indent=2, ensure_ascii=False)
    else:
        rendered = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    line = rendered + "\n"
    stream = sys.stdout
    binary = getattr(stream, "buffer", None)
    if binary is None:
        stream.write(line)
    else:
        binary.write(line.encode("utf-8"))
    stream.flush()
