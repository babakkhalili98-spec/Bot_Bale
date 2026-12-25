import tempfile
import unittest
from pathlib import Path

from bot_bale.research_inbox import ResearchInbox


class ResearchInboxTests(unittest.TestCase):
    def test_saves_and_lists_hypotheses_for_only_the_requesting_user(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "research.sqlite3"
            inbox = ResearchInbox(path)
            try:
                item_id = inbox.add("bale", "chat-1", "user-1",
                                    "آیا افزایش حجم پیش از شکست مقاومت در تایم‌فریم یک‌ساعته تکرارپذیر است؟")
                self.assertGreater(item_id, 0)
                self.assertEqual(len(inbox.recent("bale", "chat-1", "user-1")), 1)
                self.assertEqual(inbox.recent("telegram", "chat-1", "user-1"), ())
                self.assertEqual(inbox.recent("bale", "chat-1", "user-2"), ())
            finally:
                inbox.close()

            reopened = ResearchInbox(path)
            try:
                saved = reopened.recent("bale", "chat-1", "user-1")
                self.assertEqual(saved[0][0], item_id)
                self.assertEqual(saved[0][2], "pending_review")
            finally:
                reopened.close()

    def test_rejects_short_or_oversized_hypotheses(self):
        inbox = ResearchInbox(":memory:")
        try:
            with self.assertRaises(ValueError):
                inbox.add("bale", "c", "u", "خیلی کوتاه")
            with self.assertRaises(ValueError):
                inbox.add("bale", "c", "u", "x" * 4001)
        finally:
            inbox.close()

    def test_limits_inbox_listing(self):
        inbox = ResearchInbox(":memory:")
        try:
            with self.assertRaises(ValueError):
                inbox.recent("bale", "c", "u", 100)
        finally:
            inbox.close()


if __name__ == "__main__":
    unittest.main()
