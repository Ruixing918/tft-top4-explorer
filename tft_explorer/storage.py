"""Atomic local JSON writes and content hashes used by collection and snapshots."""

import hashlib
import json
from pathlib import Path


def canonical_bytes(payload) -> bytes:
    """Stable encoding makes payload identity independent of whitespace/key order."""
    return (json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def payload_digest(payload) -> str:
    """Hash a complete response to detect changed cached content on resume."""
    return hashlib.sha256(canonical_bytes(payload)).hexdigest()


def write_bytes_atomic(path: Path, content: bytes) -> None:
    """Replace one file only after its complete temporary contents are written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(content)
    temporary.replace(path)


def write_json_atomic(path: Path, payload) -> None:
    """Write readable JSON without leaving a partially written final file."""
    text = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    write_bytes_atomic(path, text.encode("utf-8"))
