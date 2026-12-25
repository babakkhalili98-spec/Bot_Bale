import json
import tempfile
import unittest
from pathlib import Path

import httpx

from bot_bale.assistant import AssistantConfigurationError, OpenAICompatibleAssistant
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

    async def test_natural_language_assistant_uses_only_read_only_engine_tool(self):
        from unittest.mock import AsyncMock
        from bot_bale.engine_client import EngineResponse

        requests = []
        engine = AsyncMock()
        engine.signals.return_value = EngineResponse(
            "v1", [{"signal_id": "S-42", "symbol": "BTCUSDT"}],
            data_timestamp="2026-12-25T00:00:00Z", request_id="req-1",
        )

        async def handler(request):
            body = json.loads(request.content)
            requests.append(body)
            if len(requests) == 1:
                return httpx.Response(200, json={"choices": [{
                    "message": {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [{
                            "id": "call-1",
                            "type": "function",
                            "function": {
                                "name": "list_signals",
                                "arguments": json.dumps({"symbol": "btcusdt", "limit": 5}),
                            },
                        }],
                    }
                }]})
            return httpx.Response(200, json={"choices": [{
                "message": {"role": "assistant", "content": "موتور یک سیگنال با شناسه S-42 برگرداند."}
            }]})

        store = SQLiteConversationStore(":memory:")
        assistant = OpenAICompatibleAssistant(
            base_url="https://provider.example/v1", api_key="test-key",
            model="test-model", store=store, engine_client=engine,
            transport=httpx.MockTransport(handler),
        )
        try:
            answer = await assistant(incoming("سیگنال‌های بیت‌کوین را نشان بده"))
            self.assertIn("S-42", answer)
            engine.signals.assert_awaited_once_with(symbol="BTCUSDT", limit=5)
            self.assertTrue(requests[0]["tools"])
            self.assertEqual(requests[1]["messages"][-1]["role"], "tool")
            self.assertIn("S-42", requests[1]["messages"][-1]["content"])
            self.assertEqual(len(store.recent(ConversationKey("bale", "c1", "u1"))), 1)
        finally:
            store.close()

    async def test_engine_tool_rejects_unsupported_timeframe_without_engine_request(self):
        from unittest.mock import AsyncMock

        engine = AsyncMock()
        store = SQLiteConversationStore(":memory:")
        assistant = OpenAICompatibleAssistant(
            base_url="https://provider.example/v1", api_key="test-key",
            model="test-model", store=store, engine_client=engine,
        )
        try:
            result = await assistant._engine_tool(
                "get_analysis", {"symbol": "BTCUSDT", "timeframe": "15m"}
            )
            self.assertIn("Unsupported timeframe", result["error"])
            engine.analyses.assert_not_awaited()
        finally:
            store.close()

    async def test_engine_tool_cannot_invoke_unknown_or_write_operation(self):
        from unittest.mock import AsyncMock

        engine = AsyncMock()
        store = SQLiteConversationStore(":memory:")
        assistant = OpenAICompatibleAssistant(
            base_url="https://provider.example/v1", api_key="test-key",
            model="test-model", store=store, engine_client=engine,
        )
        try:
            result = await assistant._engine_tool("place_order", {"symbol": "BTCUSDT"})
            self.assertIn("disallowed", result["error"])
            engine.assert_not_awaited()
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


    def test_assistant_rejects_unsafe_endpoint_and_invalid_limits(self):
        store = SQLiteConversationStore(":memory:")
        try:
            invalid = [
                {"base_url": "https://user:pass@example.com/v1"},
                {"base_url": "https://provider.example/v1?token=secret"},
                {"timeout": 0},
                {"max_history_turns": 0},
                {"max_history_turns": 101},
            ]
            for override in invalid:
                options = {
                    "base_url": "https://provider.example/v1",
                    "api_key": "test-key",
                    "model": "test-model",
                    "store": store,
                }
                options.update(override)
                with self.subTest(override=override), self.assertRaises(AssistantConfigurationError):
                    OpenAICompatibleAssistant(**options)
        finally:
            store.close()


if __name__ == "__main__":
    unittest.main()
