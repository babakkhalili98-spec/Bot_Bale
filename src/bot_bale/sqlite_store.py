"""Local persistent conversation history. Engine facts are not stored here."""

import sqlite3
from pathlib import Path

from .conversation import ConversationKey, Turn


class SQLiteConversationStore:
    def __init__(self, path: str | Path, max_turns: int = 30) -> None:
        if max_turns < 1:
            raise ValueError("max_turns must be positive")
        self._max_turns = max_turns
        db_path = str(path)
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(db_path)
        with self._db:
            self._db.execute("""
                CREATE TABLE IF NOT EXISTS conversation_turns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    platform TEXT NOT NULL, chat_id TEXT NOT NULL,
                    user_id TEXT NOT NULL, user_text TEXT NOT NULL,
                    assistant_text TEXT NOT NULL
                )
            """)
            self._db.execute("""
                CREATE INDEX IF NOT EXISTS conversation_key_idx
                ON conversation_turns(platform, chat_id, user_id, id)
            """)

    @classmethod
    def from_env(cls) -> "SQLiteConversationStore":
        import os

        path = os.getenv("BOT_HISTORY_DB", "data/conversations.sqlite3")
        try:
            max_turns = int(os.getenv("BOT_HISTORY_MAX_TURNS", "30"))
        except ValueError as exc:
            raise ValueError("BOT_HISTORY_MAX_TURNS must be an integer from 1 to 100") from exc
        if not 1 <= max_turns <= 100:
            raise ValueError("BOT_HISTORY_MAX_TURNS must be an integer from 1 to 100")
        return cls(path, max_turns=max_turns)

    @staticmethod
    def _key(key: ConversationKey) -> tuple[str, str, str]:
        return key.platform, key.chat_id, key.user_id

    def recent(self, key: ConversationKey) -> tuple[Turn, ...]:
        rows = self._db.execute(
            "SELECT user_text, assistant_text FROM conversation_turns "
            "WHERE platform=? AND chat_id=? AND user_id=? ORDER BY id DESC LIMIT ?",
            (*self._key(key), self._max_turns),
        ).fetchall()
        return tuple(Turn(*row) for row in reversed(rows))

    def append(self, key: ConversationKey, turn: Turn) -> None:
        with self._db:
            self._db.execute(
                "INSERT INTO conversation_turns "
                "(platform, chat_id, user_id, user_text, assistant_text) VALUES (?, ?, ?, ?, ?)",
                (*self._key(key), turn.user_text, turn.assistant_text),
            )
            self._db.execute(
                "DELETE FROM conversation_turns WHERE platform=? AND chat_id=? AND user_id=? "
                "AND id NOT IN (SELECT id FROM conversation_turns "
                "WHERE platform=? AND chat_id=? AND user_id=? ORDER BY id DESC LIMIT ?)",
                (*self._key(key), *self._key(key), self._max_turns),
            )

    def clear(self, key: ConversationKey) -> None:
        with self._db:
            self._db.execute(
                "DELETE FROM conversation_turns WHERE platform=? AND chat_id=? AND user_id=?",
                self._key(key),
            )

    def close(self) -> None:
        self._db.close()
