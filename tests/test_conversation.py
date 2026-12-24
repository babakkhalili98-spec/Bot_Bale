import unittest

from bot_bale.conversation import ConversationKey, InMemoryConversationStore, Turn


class ConversationTests(unittest.TestCase):
    def test_bounded_history(self):
        store = InMemoryConversationStore(max_turns=2)
        key = ConversationKey("bale", "c1", "u1")
        for i in range(3):
            store.append(key, Turn(str(i), "reply"))
        self.assertEqual([t.user_text for t in store.recent(key)], ["1", "2"])

    def test_isolation_and_clear(self):
        store = InMemoryConversationStore()
        key = ConversationKey("bale", "c1", "u1")
        other = ConversationKey("telegram", "c1", "u1")
        store.append(key, Turn("hello", "hi"))
        self.assertEqual(store.recent(other), ())
        store.clear(key)
        self.assertEqual(store.recent(key), ())

    def test_invalid_limit(self):
        with self.assertRaises(ValueError):
            InMemoryConversationStore(0)
