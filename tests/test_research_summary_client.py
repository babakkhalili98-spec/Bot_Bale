import json
import unittest

import httpx

from bot_bale.research_summary_client import (
    ResearchSummaryClient, ResearchSummaryError, format_rnd_summary,
)


class ResearchSummaryClientTests(unittest.IsolatedAsyncioTestCase):
    async def test_fetch_and_format_summary(self):
        payload = {
            "run_id": "test-run", "created_at": "2026-12-26T00:00:00Z",
            "scope": {"symbols": ["BTCUSDT"], "timeframes": ["2h", "4h"]},
            "summary": {"evaluations": 120},
            "coverage": [{"status": "VALID"}, {"status": "REJECTED"}],
            "dna_state": "RESEARCH_ONLY_PENDING_USER_APPROVAL",
        }
        async def handler(request):
            return httpx.Response(200, json=payload)
        client = ResearchSummaryClient(transport=httpx.MockTransport(handler))
        result = await client.latest()
        rendered = format_rnd_summary(result)
        self.assertIn("test-run", rendered)
        self.assertIn("ارزیابی‌ها: 120", rendered)
        self.assertIn("بدون سفارش", rendered)

    async def test_invalid_payload_is_rejected(self):
        async def handler(request):
            return httpx.Response(200, json={"not_summary": True})
        client = ResearchSummaryClient(transport=httpx.MockTransport(handler))
        with self.assertRaises(ResearchSummaryError):
            await client.latest()


if __name__ == "__main__":
    unittest.main()
