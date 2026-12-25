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

    def clear(self, platform: str, chat_id: str, user_id: str) -> int:
        """Delete only the requesting user's locally staged hypotheses."""
        with self._db:
            cursor = self._db.execute(
                "DELETE FROM research_inbox WHERE platform=? AND chat_id=? AND user_id=?",
                (platform, chat_id, user_id),
            )
        return cursor.rowcount

    def close(self) -> None:
        self._db.close()


def register_research_inbox_commands(router, inbox: ResearchInbox) -> None:
    """Register user-scoped local hypothesis staging commands."""
    async def add_hypothesis(message) -> str:
        parts = (message.text or "").split(maxsplit=1)
        if len(parts) != 2:
            return "قالب فرمان: /hypothesis متن فرضیه پژوهشی"
        try:
            item_id = inbox.add(
                message.platform, message.chat_id, message.user_id, parts[1]
            )
        except ValueError as exc:
            return str(exc)
        return (
            f"فرضیه با شناسه {item_id} در صندوق محلی ثبت شد و در وضعیت «در انتظار بررسی» است. "
            "این مورد هنوز به موتور تحلیل ارسال نشده است."
        )

    async def list_hypotheses(message) -> str:
        items = inbox.recent(message.platform, message.chat_id, message.user_id)
        if not items:
            return "صندوق فرضیه‌های پژوهشی شما خالی است."
        lines = ["فرضیه‌های ثبت‌شده شما (حداکثر ۱۰ مورد اخیر):"]
        for item_id, hypothesis, status, created_at in items:
            lines.append(f"#{item_id} | {status} | {created_at}\\n{hypothesis}")
        lines.append("وضعیت همه موارد محلی است؛ هنوز به موتور ارسال نشده‌اند.")
        return "\\n\\n".join(lines)

    async def clear_hypotheses(message) -> str:
        count = inbox.clear(message.platform, message.chat_id, message.user_id)
        return f"{count} فرضیه محلی از صندوق همین کاربر پاک شد."

    router.register("/hypothesis", add_hypothesis)
    router.register("/research-inbox", list_hypotheses)
    router.register("/clear-research-inbox", clear_hypotheses)
