"""Fail-closed owner access policy for private bot operations."""
from __future__ import annotations

import os


class AccessPolicy:
    """Allow privileged bot use only for explicitly configured platform user IDs."""

    def __init__(self, allowed_user_ids: set[str] | frozenset[str]) -> None:
        self.allowed_user_ids = frozenset(
            value.strip() for value in allowed_user_ids if value and value.strip()
        )

    @classmethod
    def from_env(cls, platform: str) -> "AccessPolicy":
        key = f"BOT_OWNER_IDS_{platform.upper()}"
        raw = os.getenv(key, "")
        return cls({part.strip() for part in raw.split(",") if part.strip()})

    def is_authorized(self, user_id: str) -> bool:
        return bool(self.allowed_user_ids) and str(user_id) in self.allowed_user_ids
