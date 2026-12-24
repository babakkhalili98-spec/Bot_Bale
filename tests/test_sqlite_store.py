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

    def test_invalid_limit(self):
        with self.assertRaises(ValueError):
            SQLiteConversationStore(":memory:", max_turns=0)
