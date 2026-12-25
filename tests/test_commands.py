import unittest

from bot_bale.commands import CommandRouter, help_command
from bot_bale.models import IncomingMessage, MessageKind


def incoming(text):
    return IncomingMessage(platform="test", user_id="u1", chat_id="c1",
                           message_id="m1", kind=MessageKind.TEXT, text=text)


class CommandTests(unittest.IsolatedAsyncioTestCase):
    async def test_registered_command(self):
        async def fallback(message):
            return "fallback"

        router = CommandRouter(fallback)
        router.register("/help", help_command)
        self.assertIn("راهنمای", await router(incoming("/HELP")))
        help_text = await help_command(incoming("/help"))
        self.assertIn("/hypothesis", help_text)
        self.assertIn("/research-inbox", help_text)
        self.assertIn("/clear-research-inbox", help_text)

    async def test_unknown_command_and_text_use_fallback(self):
        async def fallback(message):
            return message.text

        router = CommandRouter(fallback)
        self.assertEqual(await router(incoming("/unknown")), "/unknown")
        self.assertEqual(await router(incoming("hello")), "hello")

    async def test_command_with_bot_username_suffix(self):
        async def fallback(message):
            return "fallback"

        router = CommandRouter(fallback)
        router.register("/help", help_command)
        self.assertIn("راهنمای", await router(incoming("/help@my_bot")))

    async def test_duplicate_and_invalid_registration(self):
        async def fallback(message):
            return "fallback"

        router = CommandRouter(fallback)
        router.register("/help", help_command)
        with self.assertRaises(ValueError):
            router.register("/HELP", help_command)
        with self.assertRaises(ValueError):
            router.register("help", help_command)
