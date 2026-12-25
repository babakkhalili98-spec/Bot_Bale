import unittest

from bot_bale.core import MessageDispatcher
from bot_bale.models import IncomingMessage, MessageKind


class DispatcherTests(unittest.IsolatedAsyncioTestCase):
    async def test_text_message_returns_text_only_reply(self):
        async def handler(message):
            return f"received: {message.text}"

        dispatcher = MessageDispatcher(text_handler=handler)
        incoming = IncomingMessage(
            platform="test",
            user_id="u1",
            chat_id="c1",
            message_id="m1",
            kind=MessageKind.TEXT,
            text="hello",
        )

        reply = await dispatcher.dispatch(incoming)

        self.assertEqual(reply.chat_id, "c1")
        self.assertEqual(reply.text, "received: hello")
        self.assertEqual(reply.reply_to_message_id, "m1")

    async def test_voice_message_is_transcribed_then_handled(self):
        async def handler(message):
            return f"answer to: {message.text}"

        async def transcriber(message):
            return "market status"

        dispatcher = MessageDispatcher(handler, transcriber)
        incoming = IncomingMessage(
            platform="test",
            user_id="u1",
            chat_id="c1",
            message_id="m2",
            kind=MessageKind.VOICE,
            media_file_id="file-1",
        )

        reply = await dispatcher.dispatch(incoming)

        self.assertEqual(reply.text, "answer to: market status")
        self.assertEqual(reply.reply_to_message_id, "m2")

    async def test_transcription_failure_is_returned_without_stopping_dispatch(self):
        from bot_bale.transcription import TranscriptionError

        async def handler(message):
            return "must not run"

        async def transcriber(message):
            raise TranscriptionError("سرویس در دسترس نیست")

        dispatcher = MessageDispatcher(handler, transcriber)
        incoming = IncomingMessage(
            platform="test", user_id="u1", chat_id="c1", message_id="m4",
            kind=MessageKind.VOICE, media_file_id="file-4",
        )
        reply = await dispatcher.dispatch(incoming)
        self.assertIn("سرویس در دسترس نیست", reply.text)
        self.assertEqual(reply.reply_to_message_id, "m4")

    async def test_voice_without_transcriber_returns_clear_message(self):
        async def handler(message):
            return "should not be called"

        dispatcher = MessageDispatcher(handler)
        incoming = IncomingMessage(
            platform="test",
            user_id="u1",
            chat_id="c1",
            message_id="m3",
            kind=MessageKind.VOICE,
            media_file_id="file-2",
        )

        reply = await dispatcher.dispatch(incoming)

        self.assertIn("تبدیل پیام صوتی", reply.text)


if __name__ == "__main__":
    unittest.main()
