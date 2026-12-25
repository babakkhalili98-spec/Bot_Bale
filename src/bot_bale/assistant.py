"""Optional OpenAI-compatible assistant with per-user memory and read-only engine tools."""
from __future__ import annotations

import json
import os
import re
from typing import Any
from urllib.parse import urlsplit

import httpx

from .conversation import ConversationKey, Turn
from .engine_client import EngineClient, EngineClientError
from .models import IncomingMessage
from .sqlite_store import SQLiteConversationStore

SYSTEM_PROMPT = """تو دستیار گفت‌وگویی فارسی هستی. پاسخ‌ها دقیق، روشن و متناسب با سؤال باشند.
اگر پاسخ را نمی‌دانی، صریح بگو و اطلاعات نساز.
اگر ابزارهای موتور در دسترس‌اند، برای اطلاعات زنده، سیگنال، تحلیل، DNA، پژوهش و گزارش فقط از ابزارهای خواندنی موتور استفاده کن.
اگر ابزار موتور در دسترس نیست یا خطا می‌دهد، صریح بگو داده قابل دریافت نیست؛ هرگز قیمت، سیگنال، نتیجه، گزارش یا وضعیت موتور را حدس نزن.
بات فقط اطلاعات را توضیح می‌دهد؛ هیچ سفارش واقعی یا آزمایشی، معامله یا تغییر سیگنال انجام نمی‌دهد.
فرضیه پژوهشی را از یافته تأییدشده جدا کن. ثبت در صندوق محلی به معنی ارسال یا تأیید توسط موتور نیست.
از تاریخچه همین کاربر برای حفظ پیوستگی مکالمه استفاده کن و اطلاعات کاربران دیگر را افشا نکن.
"""


ENGINE_TOOLS = [
    {"type": "function", "function": {"name": "engine_health", "description": "Read engine health and data-source status.", "parameters": {"type": "object", "properties": {}, "additionalProperties": False}}},
    {"type": "function", "function": {"name": "list_signals", "description": "List engine signals, optionally filtered by symbol.", "parameters": {"type": "object", "properties": {"symbol": {"type": "string"}, "limit": {"type": "integer", "minimum": 1, "maximum": 50}}, "additionalProperties": False}}},
    {"type": "function", "function": {"name": "get_signal", "description": "Read one signal by its exact ID.", "parameters": {"type": "object", "properties": {"signal_id": {"type": "string"}}, "required": ["signal_id"], "additionalProperties": False}}},
    {"type": "function", "function": {"name": "get_analysis", "description": "Read an existing engine analysis for a symbol and timeframe.", "parameters": {"type": "object", "properties": {"symbol": {"type": "string"}, "timeframe": {"type": "string"}}, "required": ["symbol"], "additionalProperties": False}}},
    {"type": "function", "function": {"name": "get_asset_dna", "description": "Read engine-maintained asset DNA.", "parameters": {"type": "object", "properties": {"symbol": {"type": "string"}}, "required": ["symbol"], "additionalProperties": False}}},
    {"type": "function", "function": {"name": "get_performance_report", "description": "Read an engine-calculated performance report for a supported period.", "parameters": {"type": "object", "properties": {"period": {"type": "string", "enum": ["yesterday", "week", "month", "3m", "6m", "year"]}}, "required": ["period"], "additionalProperties": False}}},
    {"type": "function", "function": {"name": "list_research", "description": "Read engine research items; this tool cannot submit or change hypotheses.", "parameters": {"type": "object", "properties": {"status": {"type": "string", "maxLength": 40}}, "additionalProperties": False}}},
]


class AssistantConfigurationError(RuntimeError):
    pass


class OpenAICompatibleAssistant:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        store: SQLiteConversationStore,
        engine_client: EngineClient | None = None,
        timeout: float = 45.0,
        max_history_turns: int = 30,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        parsed_url = urlsplit(base_url.strip()) if isinstance(base_url, str) else None
        if (
            parsed_url is None
            or parsed_url.scheme not in {"https", "http"}
            or not parsed_url.netloc
            or parsed_url.username is not None
            or parsed_url.password is not None
            or parsed_url.query
            or parsed_url.fragment
        ):
            raise AssistantConfigurationError(
                "ASSISTANT_API_BASE_URL must be a valid HTTP(S) URL without credentials, query, or fragment"
            )
        if not isinstance(api_key, str) or not api_key.strip() or not isinstance(model, str) or not model.strip():
            raise AssistantConfigurationError("ASSISTANT_API_KEY and ASSISTANT_MODEL are required")
        if timeout <= 0:
            raise AssistantConfigurationError("timeout must be greater than zero")
        if isinstance(max_history_turns, bool) or not isinstance(max_history_turns, int) or not 1 <= max_history_turns <= 100:
            raise AssistantConfigurationError("max_history_turns must be an integer from 1 to 100")
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._key = api_key.strip()
        self._model = model.strip()
        self._store = store
        self._engine = engine_client
        self._timeout = timeout
        self._max_history_turns = max_history_turns
        self._transport = transport

    @classmethod
    def from_env(
        cls, store: SQLiteConversationStore, engine_client: EngineClient | None = None
    ) -> "OpenAICompatibleAssistant | None":
        base_url = os.getenv("ASSISTANT_API_BASE_URL", "").strip()
        api_key = os.getenv("ASSISTANT_API_KEY", "").strip()
        model = os.getenv("ASSISTANT_MODEL", "").strip()
        if not any((base_url, api_key, model)):
            return None
        if not all((base_url, api_key, model)):
            raise AssistantConfigurationError(
                "Set ASSISTANT_API_BASE_URL, ASSISTANT_API_KEY, and ASSISTANT_MODEL together"
            )
        return cls(
            base_url=base_url, api_key=api_key, model=model,
            store=store, engine_client=engine_client,
        )

    async def _engine_tool(self, name: str, arguments: Any) -> dict[str, Any]:
        if self._engine is None:
            return {"error": "Engine API is not configured; no engine data was fetched."}
        if not isinstance(arguments, dict):
            return {"error": "Tool arguments must be a JSON object."}

        def symbol_arg() -> str:
            symbol = arguments.get("symbol")
            if not isinstance(symbol, str) or not re.fullmatch(r"[A-Za-z0-9._-]{2,30}", symbol):
                raise ValueError("Invalid or missing symbol.")
            return symbol.upper()

        try:
            if name == "engine_health":
                response = await self._engine.health()
            elif name == "list_signals":
                params: dict[str, Any] = {}
                if "symbol" in arguments:
                    params["symbol"] = symbol_arg()
                limit = arguments.get("limit", 20)
                if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 50:
                    raise ValueError("limit must be an integer from 1 to 50.")
                params["limit"] = limit
                response = await self._engine.signals(**params)
            elif name == "get_signal":
                signal_id = arguments.get("signal_id")
                if not isinstance(signal_id, str) or not signal_id.strip() or len(signal_id) > 128:
                    raise ValueError("Invalid or missing signal_id.")
                response = await self._engine.signal(signal_id.strip())
            elif name == "get_analysis":
                symbol = symbol_arg()
                timeframe = arguments.get("timeframe")
                allowed = {"30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d"}
                if timeframe is not None and (not isinstance(timeframe, str) or timeframe not in allowed):
                    raise ValueError("Unsupported timeframe.")
                filters = {"symbol": symbol}
                if timeframe:
                    filters["timeframe"] = timeframe
                response = await self._engine.analyses(**filters)
            elif name == "get_asset_dna":
                response = await self._engine.asset_dna(symbol_arg())
            elif name == "get_performance_report":
                period = arguments.get("period")
                if not isinstance(period, str) or period not in {"yesterday", "week", "month", "3m", "6m", "year"}:
                    raise ValueError("Unsupported report period.")
                response = await self._engine.performance_report(period=period)
            elif name == "list_research":
                status = arguments.get("status")
                if status is not None and (not isinstance(status, str) or len(status) > 40):
                    raise ValueError("Invalid research status.")
                response = await self._engine.research(**({"status": status} if status else {}))
            else:
                return {"error": "Unknown or disallowed tool."}
            return {
                "api_version": response.api_version,
                "data_timestamp": response.data_timestamp,
                "request_id": response.request_id,
                "data": response.data,
            }
        except (ValueError, TypeError, EngineClientError) as exc:
            return {"error": str(exc)}

    async def __call__(self, message: IncomingMessage) -> str:
        key = ConversationKey(message.platform, message.chat_id, message.user_id)
        history = self._store.recent(key)[-self._max_history_turns:]
        messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]
        for turn in history:
            messages.append({"role": "user", "content": turn.user_text[-4000:]})
            messages.append({"role": "assistant", "content": turn.assistant_text[-4000:]})
        messages.append({"role": "user", "content": (message.text or "")[-8000:]})
        payload: dict[str, Any] = {
            "model": self._model, "messages": messages, "temperature": 0.2,
        }
        if self._engine is not None:
            payload["tools"] = ENGINE_TOOLS
            payload["tool_choice"] = "auto"

        try:
            async with httpx.AsyncClient(
                timeout=self._timeout, transport=self._transport, follow_redirects=False
            ) as client:
                for round_index in range(3):
                    response = await client.post(
                        self._url, json=payload,
                        headers={"Authorization": f"Bearer {self._key}", "Accept": "application/json"},
                    )
                    response.raise_for_status()
                    body = response.json()
                    assistant_message = body["choices"][0]["message"]
                    tool_calls = assistant_message.get("tool_calls") or []
                    if not tool_calls:
                        answer = assistant_message.get("content")
                        if not isinstance(answer, str) or not answer.strip():
                            return "پاسخ سرویس هوش مصنوعی در قالب قابل‌خواندن نبود."
                        self._store.append(key, Turn(message.text or "", answer))
                        return answer.strip()
                    if self._engine is None or round_index >= 2:
                        return "مدل درخواست ابزار نامعتبر یا بیش از حد مجاز صادر کرد؛ پاسخی از داده موتور ارائه نشد."
                    if len(tool_calls) > 4:
                        return "مدل بیش از سقف مجاز درخواست ابزار صادر کرد؛ داده‌ای از موتور دریافت نشد."
                    messages.append(assistant_message)
                    for call in tool_calls:
                        if not isinstance(call, dict):
                            return "پاسخ ابزارهای سرویس هوش مصنوعی ساختار معتبر نداشت."
                        call_id = call.get("id")
                        function = call.get("function")
                        if not isinstance(call_id, str) or not isinstance(function, dict):
                            return "پاسخ ابزارهای سرویس هوش مصنوعی ساختار معتبر نداشت."
                        name = function.get("name")
                        try:
                            arguments = json.loads(function.get("arguments", "{}"))
                        except (TypeError, ValueError):
                            arguments = None
                        result_data = await self._engine_tool(name, arguments)
                        tool_content = json.dumps(result_data, ensure_ascii=False, default=str)
                        if len(tool_content) > 20000:
                            tool_content = tool_content[:20000] + "… [خروجی ابزار کوتاه شد]"
                        messages.append({
                            "role": "tool",
                            "tool_call_id": call_id,
                            "content": tool_content,
                        })
                return "پاسخ نهایی از سرویس هوش مصنوعی دریافت نشد."
        except httpx.TimeoutException:
            return "پاسخ‌گویی هوش مصنوعی بیش از حد طول کشید؛ دوباره تلاش کن."
        except httpx.HTTPStatusError as exc:
            return f"سرویس هوش مصنوعی خطای HTTP {exc.response.status_code} برگرداند؛ تنظیمات سرویس را بررسی کن."
        except (httpx.RequestError, ValueError, KeyError, IndexError, TypeError):
            return "ارتباط با سرویس هوش مصنوعی یا قالب پاسخ آن نامعتبر بود؛ بعداً دوباره تلاش کن."

    def clear_history(self, message: IncomingMessage) -> None:
        key = ConversationKey(message.platform, message.chat_id, message.user_id)
        self._store.clear(key)
