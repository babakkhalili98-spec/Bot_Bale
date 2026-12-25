import unittest

from bot_bale.models import MessageKind, OutgoingText
from bot_bale.telegram_adapter import TelegramAdapter


class TelegramNormalizationTests(unittest.TestCase):
    def test_text_update(self):
        message = TelegramAdapter._normalize({
            "update_id": 1,
            "message": {
                "message_id": 12,
                "chat": {"id": 100},
                "from": {"id": 200},
                "text": "سلام",
            },
        })
        self.assertEqual(message.platform, "telegram")
        self.assertEqual(message.chat_id, "100")
        self.assertEqual(message.user_id, "200")
        self.assertEqual(message.kind, MessageKind.TEXT)
        self.assertEqual(message.text, "سلام")

    def test_voice_update(self):
        message = TelegramAdapter._normalize({
            "message": {
                "message_id": 13,
                "chat": {"id": 100},
                "from": {"id": 200},
                "voice": {"file_id": "voice-file"},
            },
        })
        self.assertEqual(message.kind, MessageKind.VOICE)
        self.assertEqual(message.media_file_id, "voice-file")

    def test_unsupported_update_is_normalized(self):
        message = TelegramAdapter._normalize({
            "message": {
                "message_id": 14,
                "chat": {"id": 100},
                "from": {"id": 200},
                "photo": [{"file_id": "photo-file"}],
            },
        })
        self.assertEqual(message.kind, MessageKind.UNSUPPORTED)

    def test_updates_without_message_are_ignored(self):
        self.assertIsNone(TelegramAdapter._normalize({"update_id": 2}))

    def test_reply_context_is_preserved(self):
        message = TelegramAdapter._normalize({
            "message": {
                "message_id": 15,
                "chat": {"id": 100},
                "from": {"id": 200},
                "text": "پاسخ",
                "reply_to_message": {"message_id": 9},
            },
        })
        self.assertEqual(message.reply_to_message_id, "9")


class TelegramOutgoingMessageTests(unittest.TestCase):
    def test_outgoing_text_model(self):
        message = OutgoingText(
            chat_id="100",
            text="پاسخ",
            reply_to_message_id="9",
        )
        self.assertEqual(message.chat_id, "100")
        self.assertEqual(message.reply_to_message_id, "9")

    def test_platform_message_date_is_normalized_from_unix_seconds(self):
        message = TelegramAdapter._normalize({
            "message": {
                "message_id": 99,
                "date": 1_798_761_600,
                "chat": {"id": 100},
                "from": {"id": 200},
                "text": "timestamp test",
            },
        })
        self.assertEqual(message.received_at.isoformat(), "2027-01-01T00:00:00+00:00")


class TelegramVoiceDownloadTests(unittest.IsolatedAsyncioTestCase):
    async def test_downloads_voice_file_with_bounded_http_stream(self):
        import httpx

        async def handler(request):
            if request.method == "POST":
                self.assertEqual(request.url.path, "/botsecret/getFile")
                return httpx.Response(200, json={
                    "ok": True,
                    "result": {"file_path": "voice/file_1.oga", "file_size": 5},
                })
            self.assertEqual(request.url.path, "/file/botsecret/voice/file_1.oga")
            return httpx.Response(200, content=b"audio")

        adapter = TelegramAdapter("secret", api_base="https://telegram.test",
                                  transport=httpx.MockTransport(handler))
        try:
            voice = await adapter.download_voice("file-id")
            self.assertEqual(voice.content, b"audio")
            self.assertEqual(voice.filename, "file_1.oga")
            self.assertEqual(voice.content_type, "audio/ogg")
        finally:
            await adapter.close()

    async def test_rejects_oversized_voice_from_file_metadata(self):
        import httpx
        requests = []

        async def handler(request):
            requests.append(request)
            return httpx.Response(200, json={
                "ok": True,
                "result": {"file_path": "voice/large.oga", "file_size": 5000},
            })

        adapter = TelegramAdapter("secret", api_base="https://telegram.test",
                                  transport=httpx.MockTransport(handler))
        try:
            with self.assertRaisesRegex(Exception, "size limit"):
                await adapter.download_voice("file-id", max_bytes=1024)
            self.assertEqual(len(requests), 1)
        finally:
            await adapter.close()
