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

    async def test_unsupported_message_is_rejected_without_calling_text_handler(self):
        calls = []

        async def handler(message):
            calls.append(message)
            return "should not be called"

        dispatcher = MessageDispatcher(text_handler=handler)
        incoming = IncomingMessage(
            platform="test",
            user_id="u1",
            chat_id="c1",
            message_id="m2",
            kind=MessageKind.UNSUPPORTED,
        )

        reply = await dispatcher.dispatch(incoming)

        self.assertIn("پیام متنی", reply.text)
        self.assertEqual(reply.reply_to_message_id, "m2")
        self.assertEqual(calls, [])

if __name__ == "__main__":
    unittest.main()
