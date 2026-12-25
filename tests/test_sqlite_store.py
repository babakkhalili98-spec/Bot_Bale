import tempfile
import unittest
from pathlib import Path

from bot_bale.conversation import ConversationKey, Turn
from bot_bale.sqlite_store import SQLiteConversationStore


class SQLiteStoreTests(unittest.TestCase):
    def test_persistence_limit_isolation_and_clear(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.sqlite3"
            key = ConversationKey("bale", "chat", "user")
            other = ConversationKey("telegram", "chat", "user")
            store = SQLiteConversationStore(path, max_turns=2)
            for i in range(3):
                store.append(key, Turn(str(i), "reply"))
            store.append(other, Turn("other", "answer"))
            store.close()
            store = SQLiteConversationStore(path, max_turns=2)
            try:
                self.assertEqual([t.user_text for t in store.recent(key)], ["1", "2"])
                self.assertEqual(store.recent(other), (Turn("other", "answer"),))
                store.clear(key)
                self.assertEqual(store.recent(key), ())
                self.assertEqual(len(store.recent(other)), 1)
            finally:
                store.close()

    def test_from_env_defaults_to_30_turns(self):
        from unittest.mock import patch

        with patch.dict("os.environ", {"BOT_HISTORY_DB": ":memory:"}, clear=True):
            store = SQLiteConversationStore.from_env()
            try:
                key = ConversationKey("bale", "chat", "user")
                for i in range(35):
                    store.append(key, Turn(str(i), "reply"))
                self.assertEqual(len(store.recent(key)), 30)
                self.assertEqual(store.recent(key)[0].user_text, "5")
            finally:
                store.close()

    def test_from_env_uses_configurable_turn_limit(self):
        from unittest.mock import patch

        with patch.dict("os.environ", {
            "BOT_HISTORY_DB": ":memory:",
            "BOT_HISTORY_MAX_TURNS": "3",
        }, clear=True):
            store = SQLiteConversationStore.from_env()
            try:
                key = ConversationKey("bale", "chat", "user")
                for i in range(5):
                    store.append(key, Turn(str(i), "reply"))
                self.assertEqual([turn.user_text for turn in store.recent(key)], ["2", "3", "4"])
            finally:
                store.close()

    def test_from_env_rejects_unbounded_or_invalid_turn_limit(self):
        from unittest.mock import patch

        for value in ("0", "101", "not-a-number"):
            with patch.dict("os.environ", {"BOT_HISTORY_MAX_TURNS": value}, clear=True):
                with self.assertRaisesRegex(ValueError, "BOT_HISTORY_MAX_TURNS"):
                    SQLiteConversationStore.from_env()

    def test_invalid_limit(self):
        with self.assertRaises(ValueError):
            SQLiteConversationStore(":memory:", max_turns=0)
