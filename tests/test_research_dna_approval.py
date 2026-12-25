import base64
import json
import unittest

import httpx

from bot_bale.commands import CommandRouter
from bot_bale.models import IncomingMessage, MessageKind
from bot_bale.research_dna_approval import (
    ResearchDNAApprovalClient, register_research_dna_approval_command,
)


def incoming(text, user_id="owner"):
    return IncomingMessage(
        platform="bale", user_id=user_id, chat_id="chat",
        message_id="message", kind=MessageKind.TEXT, text=text,
    )


class SummaryStub:
    async def latest(self):
        return {
            "review_candidates": [
                {"proposal_id": "0123456789abcdef", "scope": {"symbol": "BTCUSDT"}}
            ]
        }


class ApprovalTests(unittest.IsolatedAsyncioTestCase):
    async def test_client_writes_approval_to_development(self):
        calls = []
        async def handler(request):
            calls.append(request)
            return httpx.Response(201, json={"content": {"path": "ok"}})
        client = ResearchDNAApprovalClient(
            "test-token", transport=httpx.MockTransport(handler)
        )
        result = await client.approve(
            "0123456789abcdef", approved_by="bale:authorized_owner"
        )
        self.assertEqual(result, "0123456789abcdef")
        self.assertIn("/contents/data/research/dna_approvals/0123456789abcdef.json", str(calls[0].url))
        body = json.loads(calls[0].content)
        self.assertEqual(body["branch"], "development")
        self.assertIn("APPROVE_RESEARCH_DNA", base64.b64decode(body["content"]).decode())

    async def test_command_requires_current_candidate(self):
        async def handler(request):
            return httpx.Response(201, json={})
        approval = ResearchDNAApprovalClient(
            "test-token", transport=httpx.MockTransport(handler)
        )
        async def fallback(message):
            return "fallback"
        router = CommandRouter(fallback, allowed_user_ids={"owner"})
        register_research_dna_approval_command(
            router, SummaryStub(), approval
        )
        result = await router(incoming("/rnd-approve ffffffffffffffff"))
        self.assertIn("گزارش جاری", result)
        result = await router(incoming("/rnd-approve 0123456789abcdef"))
        self.assertIn("فقط به مخزن DNA پژوهشی", result)

    async def test_non_owner_cannot_approve(self):
        calls = []
        async def handler(request):
            calls.append(request)
            return httpx.Response(201, json={})
        approval = ResearchDNAApprovalClient(
            "test-token", transport=httpx.MockTransport(handler)
        )
        async def fallback(message):
            return "fallback"
        router = CommandRouter(fallback, allowed_user_ids={"owner"})
        register_research_dna_approval_command(router, SummaryStub(), approval)
        result = await router(incoming("/rnd-approve 0123456789abcdef", "intruder"))
        self.assertIn("محدود", result)
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()



    async def test_replacement_requires_reported_match_and_records_explicit_old_id(self):
        calls = []
        async def handler(request):
            calls.append(request)
            return httpx.Response(201, json={})
        class MatchingSummary:
            async def latest(self):
                return {"review_candidates": [{
                    "proposal_id": "0123456789abcdef",
                    "dna_matches": [{"existing_proposal_id": "fedcba9876543210"}],
                }]}
        approval = ResearchDNAApprovalClient("test-token", transport=httpx.MockTransport(handler))
        async def fallback(message):
            return "fallback"
        router = CommandRouter(fallback, allowed_user_ids={"owner"})
        register_research_dna_approval_command(router, MatchingSummary(), approval)
        result = await router(incoming("/rnd-replace 0123456789abcdef 1111111111111111"))
        self.assertIn("مشابه", result)
        self.assertEqual(calls, [])
        result = await router(incoming("/rnd-replace 0123456789abcdef fedcba9876543210"))
        self.assertIn("حذف نمی‌شود", result)
        body = json.loads(calls[0].content)
        payload = json.loads(base64.b64decode(body["content"]))
        self.assertEqual(payload["decision"], "REPLACE_RESEARCH_DNA")
        self.assertEqual(payload["supersedes_proposal_id"], "fedcba9876543210")
