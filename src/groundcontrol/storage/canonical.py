"""Canonical JSON serialization and deterministic SHA-256 hashing."""

from __future__ import annotations

import hashlib
import json
from typing import Any


def canonical_dumps(obj: Any) -> str:
    """Serialize any JSON-compatible value into canonical UTF-8 JSON."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def semantic_hash(obj: Any, *, version: str = "sha256-v1") -> str:
    """Compute a deterministic versioned SHA-256 digest of a structured object."""
    payload = f"{version}\0{canonical_dumps(obj)}".encode()
    return hashlib.sha256(payload).hexdigest()
