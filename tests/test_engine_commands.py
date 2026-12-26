import unittest
from unittest.mock import AsyncMock

from bot_bale.commands import CommandRouter
from bot_bale.engine_commands import register_engine_commands
from bot_bale.engine_client import EngineResponse
from bot_bale.models import IncomingMessage, MessageKind


def incoming(text):
    return IncomingMessage(
        platform="test", user_id="u1", chat_id="c1", message_id="m1",
        kind=MessageKind.TEXT, text=text,
    )


class EngineCommandTests(unittest.IsolatedAsyncioTestCase):
    async def make_router(self, client):
        async def fallback(message):
            return "fallback"

        router = CommandRouter(fallback)
        preferences = type("Preferences", (), {"enabled": lambda self, message: {
            "crypto": True, "forex": True, "energy": True, "metals": True, "indices": True,
        }})()
        service = register_engine_commands(router, client, preferences)
        return router, service

    async def test_unconfigured_client_never_fabricates_engine_data(self):
        router, _ = await self.make_router(None)
        answer = await router(incoming("/engine-status"))
        self.assertIn("پیکربندی نشده", answer)
        self.assertIn("هیچ داده‌ای از موتور دریافت نشده", answer)

    async def test_signals_command_passes_filters(self):
        client = AsyncMock()
        client.signals.return_value = EngineResponse("v1", [{"signal_id": "S-1", "market": "crypto"}])
        router, _ = await self.make_router(client)
        answer = await router(incoming("/signals btcusdt 5"))
        client.signals.assert_awaited_once_with(symbol="BTCUSDT", limit=5)
        self.assertIn("S-1", answer)

    async def test_signals_rejects_invalid_limit(self):
        client = AsyncMock()
        router, _ = await self.make_router(client)
        answer = await router(incoming("/signals BTC nope"))
        self.assertIn("عدد صحیح", answer)
        client.signals.assert_not_awaited()

    async def test_signals_rejects_out_of_range_limit(self):
        client = AsyncMock()
        router, _ = await self.make_router(client)
        answer = await router(incoming("/signals BTC 100"))
        self.assertIn("بین 1 تا 50", answer)
        client.signals.assert_not_awaited()

    async def test_signal_requires_identifier(self):
        client = AsyncMock()
        router, _ = await self.make_router(client)
        answer = await router(incoming("/signal"))
        self.assertIn("SIGNAL_ID", answer)
        client.signal.assert_not_awaited()

    async def test_signal_passes_identifier(self):
        client = AsyncMock()
        client.signal.return_value = EngineResponse("v1", {"signal_id": "persist-1"})
        router, _ = await self.make_router(client)
        await router(incoming("/signal persist-1"))
        client.signal.assert_awaited_once_with("persist-1")

    async def test_analysis_passes_symbol_and_timeframe(self):
        client = AsyncMock()
        client.analyses.return_value = EngineResponse("v1", {"bias": "neutral"})
        router, _ = await self.make_router(client)
        answer = await router(incoming("/analysis ethusdt 4H"))
        client.analyses.assert_awaited_once_with(symbol="ETHUSDT", timeframe="4h")
        self.assertIn("neutral", answer)

    async def test_dna_report_and_research_commands(self):
        client = AsyncMock()
        client.asset_dna.return_value = EngineResponse("v1", {"symbol": "BTCUSDT"})
        client.performance_report.return_value = EngineResponse("v1", {"period": "week"})
        client.research.return_value = EngineResponse("v1", [])
        router, _ = await self.make_router(client)
        await router(incoming("/dna btcusdt"))
        await router(incoming("/report week"))
        await router(incoming("/research testing"))
        client.asset_dna.assert_awaited_once_with("BTCUSDT")
        client.performance_report.assert_awaited_once_with(period="week")
        client.research.assert_awaited_once_with(status="testing")

    async def test_report_supports_all_requested_periods_and_persian_aliases(self):
        client = AsyncMock()
        client.performance_report.return_value = EngineResponse("v1", {"period": "3m"})
        router, _ = await self.make_router(client)
        cases = [
            ("yesterday", "yesterday"), ("دیروز", "yesterday"),
            ("week", "week"), ("هفته", "week"),
            ("month", "month"), ("ماه", "month"),
            ("3m", "3m"), ("سه‌ماه", "3m"),
            ("6m", "6m"), ("شش‌ماه", "6m"),
            ("year", "year"), ("سال", "year"),
        ]
        for requested, canonical in cases:
            await router(incoming(f"/report {requested}"))
            self.assertEqual(
                client.performance_report.await_args.kwargs,
                {"period": canonical},
            )
        self.assertEqual(client.performance_report.await_count, len(cases))

    async def test_report_rejects_unknown_period_without_engine_request(self):
        client = AsyncMock()
        router, _ = await self.make_router(client)
        answer = await router(incoming("/report forever"))
        self.assertIn("بازه گزارش معتبر نیست", answer)
        client.performance_report.assert_not_awaited()

    async def test_engine_errors_are_reported_without_crashing(self):
        from bot_bale.engine_client import EngineTransportError
        client = AsyncMock()
        client.health.side_effect = EngineTransportError("Engine request timed out")
        router, _ = await self.make_router(client)
        answer = await router(incoming("/engine-status"))
        self.assertIn("ناموفق", answer)
        self.assertIn("timed out", answer)

    async def test_output_is_bounded(self):
        client = AsyncMock()
        client.health.return_value = EngineResponse("v1", {"blob": "x" * 5000})
        router, _ = await self.make_router(client)
        answer = await router(incoming("/engine-status"))
        self.assertLess(len(answer), 3700)


if __name__ == "__main__":
    unittest.main()
