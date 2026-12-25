"""Local staging inbox for user-approved research hypotheses.

Items remain local drafts until an authenticated engine-side intake API exists.
This module never sends data to AI_Signal_Engine.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path


class ResearchInbox:
    def __init__(self, path: str | Path) -> None:
        db_path = str(path)
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(db_path)
        with self._db:
            self._db.execute("""
                CREATE TABLE IF NOT EXISTS research_inbox (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    platform TEXT NOT NULL,
                    chat_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    hypothesis TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending_review',
                    created_at TEXT NOT NULL
                )
            """)
            self._db.execute("""
                CREATE INDEX IF NOT EXISTS research_inbox_owner_idx
                ON research_inbox(platform, chat_id, user_id, id DESC)
            """)

    def add(self, platform: str, chat_id: str, user_id: str, hypothesis: str) -> int:
        text = hypothesis.strip()
        if len(text) < 12:
            raise ValueError("فرضیه باید دست‌کم ۱۲ نویسه داشته باشد.")
        if len(text) > 4000:
            raise ValueError("طول فرضیه نباید بیشتر از ۴۰۰۰ نویسه باشد.")
        created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._db:
            cursor = self._db.execute(
                "INSERT INTO research_inbox "
                "(platform, chat_id, user_id, hypothesis, created_at) VALUES (?, ?, ?, ?, ?)",
                (platform, chat_id, user_id, text, created_at),
            )
        return int(cursor.lastrowid)

    def recent(self, platform: str, chat_id: str, user_id: str, limit: int = 10):
        if not 1 <= limit <= 50:
            raise ValueError("limit must be between 1 and 50")
        rows = self._db.execute(
            "SELECT id, hypothesis, status, created_at FROM research_inbox "
            "WHERE platform=? AND chat_id=? AND user_id=? ORDER BY id DESC LIMIT ?",
            (platform, chat_id, user_id, limit),
        ).fetchall()
        return tuple(rows)

    def close(self) -> None:
        self._db.close()
