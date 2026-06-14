"""Filesystem-safe names for session artifacts."""

from __future__ import annotations

import hashlib
import re


def short_hash(value: str) -> str:
    return hashlib.sha1(value.encode("utf-8")).hexdigest()[:8]


def safe_name(value: str, fallback_prefix: str = "item") -> str:
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("_")
    if safe:
        return safe
    return f"{fallback_prefix}_{short_hash(value)}"


def unique_safe_name(value: str, used: dict[str, str], fallback_prefix: str = "item") -> str:
    base = safe_name(value, fallback_prefix=fallback_prefix)
    existing = used.get(base)
    if existing is None or existing == value:
        used[base] = value
        return base

    name = f"{base}_{short_hash(value)}"
    used[name] = value
    return name
