"""Canonical timestamp handling for external platform and engine data.

Internally every timestamp is an aware UTC datetime. Numeric Unix epochs are
accepted in seconds or milliseconds; ISO-8601 strings are accepted as well.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def normalize_timestamp(value: Any) -> datetime:
    """Convert seconds, milliseconds, ISO-8601, or datetime to UTC.

    Numeric epochs with magnitude >= 100 billion are interpreted as
    milliseconds; smaller numeric epochs are interpreted as seconds.
    Missing values use the current UTC time. Invalid values raise ValueError.
    """
    if value is None:
        return datetime.now(timezone.utc)
    if isinstance(value, bool):
        raise ValueError("boolean is not a valid timestamp")
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, (int, float)):
        epoch = float(value)
        if abs(epoch) >= 100_000_000_000:
            epoch /= 1000.0
        try:
            parsed = datetime.fromtimestamp(epoch, tz=timezone.utc)
        except (OverflowError, OSError, ValueError) as exc:
            raise ValueError("timestamp is outside the supported range") from exc
    elif isinstance(value, str):
        raw = value.strip()
        if not raw:
            raise ValueError("timestamp must not be empty")
        try:
            numeric = float(raw)
        except ValueError:
            iso = raw[:-1] + "+00:00" if raw.endswith(("Z", "z")) else raw
            try:
                parsed = datetime.fromisoformat(iso)
            except ValueError as exc:
                raise ValueError("timestamp must be Unix epoch or ISO-8601") from exc
        else:
            return normalize_timestamp(numeric)
    else:
        raise ValueError("unsupported timestamp type")

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def timestamp_to_iso8601(value: Any) -> str:
    """Return a canonical UTC ISO-8601 string ending in Z."""
    return normalize_timestamp(value).isoformat(timespec="milliseconds").replace("+00:00", "Z")
