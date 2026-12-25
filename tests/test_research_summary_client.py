import json
import unittest

import httpx

from bot_bale.research_summary_client import (
    ResearchSummaryClient, ResearchSummaryError, format_rnd_summary, format_dna_report,
)


class ResearchSummaryClientTests(unittest.IsolatedAsyncioTestCase):
    async def test_fetch_and_format_summary(self):
        payload = {
            "run_id": "test-run", "created_at": "2026-12-26T00:00:00Z",
            "scope": {"symbols": ["BTCUSDT"], "timeframes": ["2h", "4h"]},
            "summary": {"evaluations": 120},
            "coverage": [{"status": "VALID"}, {"status": "REJECTED"}],
            "dna_state": "RESEARCH_ONLY_AWAITING_USER_APPROVAL",
            "review_candidate_count": 1,
            "dna_conflict_report": {"matched_candidates": 1, "matches": [{
                "proposal_id": "new-id", "existing_proposal_id": "old-id",
                "status": "CONFLICTING_EVIDENCE", "scope": {"symbol": "BTCUSDT"}
            }]},
            "review_candidates": [{
                "proposal_id": "0123456789abcdef",
                "scope": {"symbol": "BTCUSDT", "timeframe": "2h",
                          "direction": "BUY", "tool": "ema_cross", "horizon_bars": 3},
                "metrics": {
                    "train": {"samples": 40, "mean_forward_return": 0.01,
                              "median_forward_return": 0.005, "directional_hit_rate": 0.6},
                    "validation": {"samples": 35, "mean_forward_return": 0.02,
                                   "median_forward_return": 0.01, "directional_hit_rate": 0.65},
                    "oos": {"samples": 32, "mean_forward_return": 0.015,
                            "median_forward_return": 0.01, "directional_hit_rate": 0.62},
                },
            }],
        }
        async def handler(request):
            return httpx.Response(200, json=payload)
        client = ResearchSummaryClient(transport=httpx.MockTransport(handler))
        result = await client.latest()
        rendered = format_rnd_summary(result)
        self.assertIn("test-run", rendered)
        self.assertIn("ارزیابی‌ها: 120", rendered)
        self.assertIn("بدون سفارش", rendered)
        self.assertIn("0123456789abcdef", rendered)
        self.assertIn("اعتبارسنجی", rendered)
        self.assertIn("آزمون خارج از نمونه", rendered)
        self.assertIn("CONFLICTING_EVIDENCE", rendered)
        self.assertIn("old-id", rendered)

    async def test_invalid_payload_is_rejected(self):
        async def handler(request):
            return httpx.Response(200, json={"not_summary": True})
        client = ResearchSummaryClient(transport=httpx.MockTransport(handler))
        with self.assertRaises(ResearchSummaryError):
            await client.latest()


if __name__ == "__main__":
    unittest.main()



def test_printer_friendly_dna_report_lists_approved_evidence():
    rendered = format_dna_report({
        "run_id": "run-1",
        "created_at": "2026-12-26T00:00:00Z",
        "research_dna_registry": [{
            "proposal_id": "abc123",
            "approved_by": "owner",
            "approved_at": "2026-12-25T00:00:00Z",
            "scope": {"symbol": "BTCUSDT", "timeframe": "1h",
                      "direction": "BUY", "tool": "ema", "horizon_bars": 3},
            "metrics": {"oos": {"samples": 50, "mean_forward_return": 0.01,
                                "median_forward_return": 0.008,
                                "directional_hit_rate": 0.6}},
            "production_activation": "PROHIBITED_WITHOUT_SEPARATE_EXPLICIT_APPROVAL",
        }],
    })
    assert "گزارش قابل چاپ DNA پژوهشی" in rendered
    assert "BTCUSDT" in rendered
    assert "abc123" in rendered
    assert "PROHIBITED_WITHOUT_SEPARATE_EXPLICIT_APPROVAL" in rendered
