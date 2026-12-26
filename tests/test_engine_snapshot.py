import json
import unittest
from datetime import datetime, timezone

import httpx

from bot_bale.engine_client import EngineConfigurationError, EngineResponseError
from bot_bale.engine_snapshot import PublishedSnapshotClient, DEFAULT_SNAPSHOT_URL


def snapshot(**overrides):
    data = {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "engine": "AI_Signal_Engine",
        "source_commit": "abc123",
        "mode": "signal_only",
        "execution_allowed": False,
        "scan_status": "signals_found",
        "signal_count": 1,
        "signals": [{
            "signal_id": "sig-1",
            "report_id": "rep-1",
            "symbol": "BTCUSDT",
            "market": "crypto",
            "timeframe": "4h",
            "direction": "BUY",
            "status": "ACTIVE",
        }],
    }
    data.update(overrides)
    return data


class PublishedSnapshotClientTests(unittest.IsolatedAsyncioTestCase):
    async def test_default_url_is_the_engine_publication_file(self):
        client = PublishedSnapshotClient()
        self.assertIn("AI_Signal_Engine/development/published/latest_signals.json", DEFAULT_SNAPSHOT_URL)
        await client.close()

    async def test_reads_status_and_signals_using_get_only(self):
        methods = []

        async def handler(request):
            methods.append(request.method)
            return httpx.Response(200, json=snapshot())

        client = PublishedSnapshotClient(transport=httpx.MockTransport(handler))
        health = await client.health()
        signals = await client.signals(symbol="btcusdt", timeframe="4H", limit=5)
        self.assertEqual(health.data["signal_count"], 1)
        self.assertEqual(health.data["status"], "snapshot_available")
        self.assertFalse(health.data["execution_allowed"])
        self.assertEqual(signals.data[0]["signal_id"], "sig-1")
        self.assertEqual(methods, ["GET", "GET"])

    async def test_signal_lookup_uses_persistent_id(self):
        async def handler(request):
            return httpx.Response(200, json=snapshot())

        client = PublishedSnapshotClient(transport=httpx.MockTransport(handler))
        result = await client.signal("sig-1")
        self.assertEqual(result.data["symbol"], "BTCUSDT")

    async def test_marks_old_snapshot_stale(self):
        async def handler(request):
            return httpx.Response(200, json=snapshot(generated_at_utc="2020-01-01T00:00:00Z"))

        client = PublishedSnapshotClient(transport=httpx.MockTransport(handler))
        health = await client.health()
        self.assertEqual(health.data["status"], "stale_snapshot")

    async def test_rejects_snapshot_that_allows_execution(self):
        async def handler(request):
            return httpx.Response(200, json=snapshot(execution_allowed=True))

        client = PublishedSnapshotClient(transport=httpx.MockTransport(handler))
        with self.assertRaisesRegex(EngineResponseError, "read-only"):
            await client.health()

    async def test_rejects_count_mismatch(self):
        async def handler(request):
            return httpx.Response(200, json=snapshot(signal_count=9))

        client = PublishedSnapshotClient(transport=httpx.MockTransport(handler))
        with self.assertRaisesRegex(EngineResponseError, "does not match"):
            await client.signals()

    async def test_rejects_non_github_or_non_https_urls(self):
        for url in (
            "http://raw.githubusercontent.com/a/b/development/published/latest_signals.json",
            "https://example.com/a/b/development/published/latest_signals.json",
        ):
            with self.subTest(url=url), self.assertRaises(EngineConfigurationError):
                PublishedSnapshotClient(url)

    async def test_missing_signal_is_reported(self):
        async def handler(request):
            return httpx.Response(200, json=snapshot())

        client = PublishedSnapshotClient(transport=httpx.MockTransport(handler))
        with self.assertRaisesRegex(EngineResponseError, "not found"):
            await client.signal("missing")


if __name__ == "__main__":
    unittest.main()
