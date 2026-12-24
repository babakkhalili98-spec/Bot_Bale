import unittest
from unittest.mock import AsyncMock, patch

from bot_bale import bale_runner, telegram_runner
from bot_bale.models import IncomingMessage, MessageKind, OutgoingText


class RunnerTests(unittest.IsolatedAsyncioTestCase):
    async def _check_runner(self, module, token_name, adapter_name):
        fake_adapter = AsyncMock()
        fake_adapter.get_me.return_value = {"id": 123, "username": "test_bot"}

        with (
            patch.object(module, "load_dotenv") as load_dotenv,
            patch.dict("os.environ", {token_name: "test-secret", "BOT_HISTORY_DB": ":memory:"}, clear=True),
            patch.object(module, adapter_name, return_value=fake_adapter) as adapter_cls,
        ):
            await module.start()

        load_dotenv.assert_called_once_with()
        adapter_cls.assert_called_once_with("test-secret")
        fake_adapter.get_me.assert_awaited_once_with()
        fake_adapter.polling_loop.assert_awaited_once()
        fake_adapter.close.assert_awaited_once()

        dispatcher = fake_adapter.polling_loop.await_args.args[0]
        self.assertTrue(callable(getattr(dispatcher, "dispatch", None)))
        return dispatcher

    async def test_telegram_runner_starts_and_routes_help(self):
        dispatcher = await self._check_runner(
            telegram_runner, "TELEGRAM_BOT_TOKEN", "TelegramAdapter"
        )
        response = await dispatcher.dispatch(
            IncomingMessage(
                platform="telegram",
                user_id="2",
                chat_id="3",
                message_id="4",
                kind=MessageKind.TEXT,
                text="/help",
            )
        )
        self.assertIsInstance(response, OutgoingText)
        self.assertIn("راهنمای ربات", response.text)

    async def test_bale_runner_starts_and_closes_adapter(self):
        await self._check_runner(bale_runner, "BALE_BOT_TOKEN", "BaleAdapter")

    async def test_telegram_runner_requires_token(self):
        with (
            patch.object(telegram_runner, "load_dotenv"),
            patch.dict("os.environ", {}, clear=True),
            patch.object(telegram_runner, "TelegramAdapter") as adapter_cls,
        ):
            with self.assertRaisesRegex(RuntimeError, "TELEGRAM_BOT_TOKEN"):
                await telegram_runner.start()
        adapter_cls.assert_not_called()

    async def test_bale_runner_requires_token(self):
        with (
            patch.object(bale_runner, "load_dotenv"),
            patch.dict("os.environ", {}, clear=True),
            patch.object(bale_runner, "BaleAdapter") as adapter_cls,
        ):
            with self.assertRaisesRegex(RuntimeError, "BALE_BOT_TOKEN"):
                await bale_runner.start()
        adapter_cls.assert_not_called()

    async def test_adapter_is_closed_if_startup_fails(self):
        fake_adapter = AsyncMock()
        fake_adapter.get_me.side_effect = RuntimeError("startup failed")
        with (
            patch.object(telegram_runner, "load_dotenv"),
            patch.dict("os.environ", {"TELEGRAM_BOT_TOKEN": "test-secret"}, clear=True),
            patch.object(telegram_runner, "TelegramAdapter", return_value=fake_adapter),
        ):
            with self.assertRaisesRegex(RuntimeError, "startup failed"):
                await telegram_runner.start()
        fake_adapter.close.assert_awaited_once()
