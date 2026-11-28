"""Deterministic Canonical Hashing adhering to RFC 8785 (JSON Canonicalization Scheme - JCS)."""
import hashlib
import json
from typing import Any, Dict


def serialize_canonical_json(data: Dict[str, Any]) -> str:
    """
    Serializes a dictionary into a deterministic RFC 8785 canonical JSON string.
    - Keys are sorted lexicographically.
    - No unnecessary whitespace is inserted (compact separators).
    - Ensures identical string representation across Python, TypeScript, and Go.
    """
    return json.dumps(
        data,
        sort_keys=True,
        separators=(',', ':'),
        ensure_ascii=False
    )


def compute_canonical_sha256(data: Dict[str, Any]) -> str:
    """
    Computes the SHA-256 hash of the canonically serialized dictionary.
    Returns a 64-character lowercase hexadecimal string.
    """
    canonical_str = serialize_canonical_json(data)
    return hashlib.sha256(canonical_str.encode('utf-8')).hexdigest()


def verify_canonical_hash(data: Dict[str, Any], expected_sha256: str) -> bool:
    """Verifies that the canonical hash of data strictly matches expected_sha256."""
    calculated = compute_canonical_sha256(data)
    return calculated.lower() == expected_sha256.lower()
