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



class BalePollingAcknowledgementTests(unittest.IsolatedAsyncioTestCase):
    async def test_get_updates_defers_offset_acknowledgement(self):
        import json
        import httpx

        requests = []
        async def handler(request):
            requests.append(json.loads(request.content))
            return httpx.Response(200, json={"ok": True, "result": [{"update_id": 7}]})

        adapter = BaleAdapter("test-token", transport=httpx.MockTransport(handler))
        try:
            await adapter.get_updates()
            self.assertIsNone(adapter._offset)
            await adapter.get_updates()
            self.assertNotIn("offset", requests[1])
        finally:
            await adapter.close()
