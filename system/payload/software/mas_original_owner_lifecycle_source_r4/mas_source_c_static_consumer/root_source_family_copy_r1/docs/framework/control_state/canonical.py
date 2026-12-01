"""Canonical byte and identity helpers shared by current-state modules."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Mapping


def canonical_json_bytes(value: Any) -> bytes:
    """Return deterministic compact UTF-8 JSON with no BOM or trailing newline."""

    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def bytes_identity(value: bytes) -> dict[str, object]:
    return {"bytes": len(value), "sha256": sha256_bytes(value)}


def file_identity(path: Path) -> dict[str, object]:
    return bytes_identity(path.read_bytes())


def load_exact_json(path: Path) -> tuple[Any, bytes]:
    raw = path.read_bytes()
    return load_exact_json_bytes(raw, str(path)), raw


def load_exact_json_bytes(raw: bytes, label: str) -> Any:
    if raw.startswith(b"\xef\xbb\xbf"):
        raise ValueError(f"BOM is forbidden: {label}")
    value = json.loads(raw.decode("utf-8"))
    return value


def require_exact_keys(
    value: Mapping[str, object], expected: set[str], label: str
) -> None:
    actual = set(value)
    if actual != expected:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        raise ValueError(f"{label} closed-world mismatch: missing={missing}; extra={extra}")


def verify_identity(value: bytes, identity: Mapping[str, object], label: str) -> None:
    require_exact_keys(identity, {"bytes", "sha256"}, f"{label}.identity")
    if identity["bytes"] != len(value):
        raise ValueError(f"{label} byte-count drift")
    if identity["sha256"] != sha256_bytes(value):
        raise ValueError(f"{label} sha256 drift")
