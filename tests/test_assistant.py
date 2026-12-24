import json
import tempfile
import unittest
from pathlib import Path

import httpx

from bot_bale.assistant import OpenAICompatibleAssistant
from bot_bale.conversation import ConversationKey
from bot_bale.models import IncomingMessage, MessageKind
from bot_bale.sqlite_store import SQLiteConversationStore


def incoming(text):
    return IncomingMessage(
        platform="bale", user_id="u1", chat_id="c1", message_id="m1",
        kind=MessageKind.TEXT, text=text,
    )


class AssistantTests(unittest.IsolatedAsyncioTestCase):
    async def test_assistant_answers_and_persists_per_user_history(self):
        requests = []

        async def handler(request):
            body = json.loads(request.content)
            requests.append(body)
            return httpx.Response(200, json={
                "choices": [{"message": {"content": "پاسخ آزمایشی"}}]
            })

        with tempfile.TemporaryDirectory() as directory:
            store = SQLiteConversationStore(Path(directory) / "nested" / "history.sqlite3")
            assistant = OpenAICompatibleAssistant(
                base_url="https://provider.example/v1",
                api_key="test-key",
                model="test-model",
                store=store,
                transport=httpx.MockTransport(handler),
            )
            try:
                first = await assistant(incoming("سلام"))
                second = await assistant(incoming("ادامه بده"))
                self.assertEqual(first, "پاسخ آزمایشی")
                self.assertEqual(second, "پاسخ آزمایشی")
                self.assertEqual(len(requests), 2)
                self.assertTrue(any(m["role"] == "assistant" and m["content"] == "پاسخ آزمایشی"
                                    for m in requests[1]["messages"]))
                self.assertEqual(len(store.recent(ConversationKey("bale", "c1", "u1"))), 2)
                assistant.clear_history(incoming("forget"))
                self.assertEqual(store.recent(ConversationKey("bale", "c1", "u1")), ())
            finally:
                store.close()

    async def test_provider_error_is_returned_without_storing_turn(self):
        async def handler(request):
            return httpx.Response(503, json={"error": "unavailable"})

        store = SQLiteConversationStore(":memory:")
        assistant = OpenAICompatibleAssistant(
            base_url="https://provider.example/v1",
            api_key="test-key",
            model="test-model",
            store=store,
            transport=httpx.MockTransport(handler),
        )
        try:
            answer = await assistant(incoming("سلام"))
            self.assertIn("HTTP 503", answer)
            self.assertEqual(store.recent(ConversationKey("bale", "c1", "u1")), ())
        finally:
            store.close()


if __name__ == "__main__":
    unittest.main()
