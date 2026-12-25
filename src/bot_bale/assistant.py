"""Optional OpenAI-compatible conversational backend with per-user memory."""
from __future__ import annotations

import os
from typing import Any

import httpx

from .conversation import ConversationKey, Turn
from .models import IncomingMessage
from .sqlite_store import SQLiteConversationStore

SYSTEM_PROMPT = """تو دستیار گفت‌وگویی فارسی هستی. پاسخ‌ها دقیق، روشن و متناسب با سؤال باشند.
اگر پاسخ را نمی‌دانی، صریح بگو و اطلاعات نساز.
اطلاعات زنده موتور تحلیل فقط از فرمان‌ها و API رسمی موتور قابل دریافت است؛ هرگز قیمت،
سیگنال، نتیجه، گزارش یا وضعیت موتور را حدس نزن.
بات فقط اطلاعات را توضیح می‌دهد؛ هیچ سفارش واقعی یا آزمایشی، معامله یا تغییر سیگنال انجام نمی‌دهد.
فرضیه پژوهشی را از یافته تأییدشده جدا کن. اگر کاربر خواست یک فرضیه را برای پیگیری نگه دارد، متن دقیق و قابل‌آزمون آن را با فرمان /hypothesis ثبت می‌کند؛ ثبت در صندوق محلی به معنی ارسال یا تأیید توسط موتور نیست. اگر سؤال مبهم است فقط یک سؤال روشن‌کننده بپرس.
از تاریخچه همین کاربر برای حفظ پیوستگی مکالمه استفاده کن و اطلاعات کاربران دیگر را افشا نکن.
"""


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
        timeout: float = 45.0,
        max_history_turns: int = 8,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not base_url.startswith(("https://", "http://")):
            raise AssistantConfigurationError("ASSISTANT_API_BASE_URL must be an HTTP(S) URL")
        if not api_key.strip() or not model.strip():
            raise AssistantConfigurationError("ASSISTANT_API_KEY and ASSISTANT_MODEL are required")
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._key = api_key.strip()
        self._model = model.strip()
        self._store = store
        self._timeout = timeout
        self._max_history_turns = max_history_turns
        self._transport = transport

    @classmethod
    def from_env(cls, store: SQLiteConversationStore) -> "OpenAICompatibleAssistant | None":
        base_url = os.getenv("ASSISTANT_API_BASE_URL", "").strip()
        api_key = os.getenv("ASSISTANT_API_KEY", "").strip()
        model = os.getenv("ASSISTANT_MODEL", "").strip()
        if not any((base_url, api_key, model)):
            return None
        if not all((base_url, api_key, model)):
            raise AssistantConfigurationError(
                "Set ASSISTANT_API_BASE_URL, ASSISTANT_API_KEY, and ASSISTANT_MODEL together"
            )
        return cls(base_url=base_url, api_key=api_key, model=model, store=store)

    async def __call__(self, message: IncomingMessage) -> str:
        key = ConversationKey(message.platform, message.chat_id, message.user_id)
        history = self._store.recent(key)[-self._max_history_turns:]
        messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
        for turn in history:
            messages.append({"role": "user", "content": turn.user_text[-4000:]})
            messages.append({"role": "assistant", "content": turn.assistant_text[-4000:]})
        messages.append({"role": "user", "content": (message.text or "")[-8000:]})
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "temperature": 0.2,
        }
        try:
            async with httpx.AsyncClient(timeout=self._timeout, transport=self._transport, follow_redirects=False) as client:
                response = await client.post(
                    self._url,
                    json=payload,
                    headers={"Authorization": f"Bearer {self._key}", "Accept": "application/json"},
                )
                response.raise_for_status()
                body = response.json()
        except httpx.TimeoutException:
            return "پاسخ‌گویی هوش مصنوعی بیش از حد طول کشید؛ دوباره تلاش کن."
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            return f"سرویس هوش مصنوعی خطای HTTP {status} برگرداند؛ تنظیمات سرویس را بررسی کن."
        except (httpx.RequestError, ValueError):
            return "فعلاً ارتباط با سرویس هوش مصنوعی برقرار نشد؛ بعداً دوباره تلاش کن."

        try:
            answer = body["choices"][0]["message"]["content"]
            if not isinstance(answer, str) or not answer.strip():
                raise ValueError("empty assistant response")
        except (KeyError, IndexError, TypeError, ValueError):
            return "پاسخ سرویس هوش مصنوعی در قالب قابل‌خواندن نبود."

        self._store.append(key, Turn(message.text or "", answer))
        return answer.strip()

    def clear_history(self, message: IncomingMessage) -> None:
        """Clear only the requesting user's conversation history."""
        key = ConversationKey(message.platform, message.chat_id, message.user_id)
        self._store.clear(key)
