import unittest

from bot_bale.commands import CommandRouter, help_command, whoami_command
from bot_bale.models import IncomingMessage, MessageKind


def incoming(text, user_id="u1"):
    return IncomingMessage(platform="test", user_id=user_id, chat_id="c1",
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

    async def test_owner_only_mode_denies_non_owner_commands_and_text(self):
        calls = []
        async def fallback(message):
            calls.append(message.text)
            return "private-data"

        router = CommandRouter(fallback, allowed_user_ids={"owner-1"})
        router.register("/help", help_command)
        router.register("/whoami", whoami_command)
        router.register("/private", fallback)
        self.assertIn("محدود", await router(incoming("/private", "intruder")))
        self.assertIn("محدود", await router(incoming("show data", "intruder")))
        self.assertIn("User ID: intruder", await router(incoming("/whoami", "intruder")))
        self.assertEqual(calls, [])
        self.assertEqual(await router(incoming("/private", "owner-1")), "private-data")

    async def test_empty_owner_allowlist_is_fail_closed(self):
        async def fallback(message):
            return "must-not-run"

        router = CommandRouter(fallback, allowed_user_ids=set())
        router.register("/whoami", whoami_command)
        self.assertIn("محدود", await router(incoming("/dna BTC")))
        self.assertIn("User ID: u1", await router(incoming("/whoami")))
