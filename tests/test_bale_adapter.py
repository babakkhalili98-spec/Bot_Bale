import unittest

from bot_bale.bale_adapter import BaleAdapter
from bot_bale.models import MessageKind


class BaleNormalizationTests(unittest.TestCase):
    def test_text_update(self):
        message = BaleAdapter._normalize({
            "update_id": 1,
            "message": {
                "message_id": 12,
                "chat": {"id": 100},
                "from": {"id": 200},
                "text": "سلام",
            },
        })
        self.assertEqual(message.platform, "bale")
        self.assertEqual(message.chat_id, "100")
        self.assertEqual(message.user_id, "200")
        self.assertEqual(message.kind, MessageKind.TEXT)
        self.assertEqual(message.text, "سلام")

    def test_unsupported_update_is_normalized(self):
        message = BaleAdapter._normalize({
            "message": {
                "message_id": 14,
                "chat": {"id": 100},
                "from": {"id": 200},
                "photo": [{"file_id": "photo-file"}],
            },
        })
        self.assertEqual(message.kind, MessageKind.UNSUPPORTED)


    def test_voice_update_is_unsupported_and_has_no_media_file_id(self):
        message = BaleAdapter._normalize({
            "message": {
                "message_id": 15,
                "chat": {"id": 100},
                "from": {"id": 200},
                "voice": {"file_id": "must-not-be-downloaded"},
            },
        })
        self.assertEqual(message.kind, MessageKind.UNSUPPORTED)
        self.assertFalse(hasattr(message, "media_file_id"))

    def test_updates_without_message_are_ignored(self):
        self.assertIsNone(BaleAdapter._normalize({"update_id": 2}))

    def test_platform_message_date_is_normalized_from_unix_seconds(self):
        message = BaleAdapter._normalize({
            "message": {
                "message_id": 99,
                "date": 1_798_761_600,
                "chat": {"id": 100},
                "from": {"id": 200},
                "text": "timestamp test",
            },
        })
        self.assertEqual(message.received_at.isoformat(), "2027-01-01T00:00:00+00:00")
