"""Telegram Bot API long-polling adapter.

Uses the Bot API directly over HTTPS. No token is hard-coded or logged.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

from .models import IncomingMessage, MessageKind, OutgoingText
from .time_utils import normalize_timestamp

logger = logging.getLogger(__name__)


class TelegramAPIError(RuntimeError):
    pass


class TelegramAdapter:
    platform_name = "telegram"

    def __init__(
        self,
        token: str,
        *,
        api_base: str = "https://api.telegram.org",
        timeout: float = 40.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not token or not token.strip():
            raise ValueError("Telegram bot token is required")
        self._token = token.strip()
        self._base = api_base.rstrip("/")
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout, connect=10.0), transport=transport
        )
        self._offset: int | None = None

    async def close(self) -> None:
        await self._client.aclose()

    async def _call(
        self, method: str, payload: dict[str, Any] | None = None
    ) -> Any:
        url = f"{self._base}/bot{self._token}/{method}"
        try:
            response = await self._client.post(url, json=payload or {})
            response.raise_for_status()
            body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            # Do not include request URL: it contains the bot token.
            raise TelegramAPIError(
                f"Telegram API transport error in {method}"
            ) from exc
        if not isinstance(body, dict) or not body.get("ok"):
            description = (
                body.get("description", "unknown API error")
                if isinstance(body, dict)
                else "invalid API response"
            )
            raise TelegramAPIError(
                f"Telegram API {method} failed: {description}"
            )
        return body.get("result")

    async def get_me(self) -> dict[str, Any]:
        result = await self._call("getMe")
        if not isinstance(result, dict):
            raise TelegramAPIError(
                "Telegram getMe returned an unexpected response"
            )
        return result

    @staticmethod
    def _normalize(update: dict[str, Any]) -> IncomingMessage | None:
        message = update.get("message") or update.get("edited_message")
        if not isinstance(message, dict):
            return None

        chat = message.get("chat") or {}
        sender = message.get("from") or {}
        chat_id = chat.get("id")
        user_id = sender.get("id", chat_id)
        message_id = message.get("message_id")
        if chat_id is None or user_id is None or message_id is None:
            return None

        text = message.get("text")
        if isinstance(text, str) and text.strip():
            kind = MessageKind.TEXT
        else:
            kind, text = MessageKind.UNSUPPORTED, None

        reply = message.get("reply_to_message") or {}
        reply_id = reply.get("message_id")
        return IncomingMessage(
            platform="telegram",
            user_id=str(user_id),
            chat_id=str(chat_id),
            message_id=str(message_id),
            kind=kind,
            text=text,
            received_at=normalize_timestamp(message.get("date")),
            reply_to_message_id=str(reply_id) if reply_id is not None else None,
        )

    async def get_updates(self, *, long_poll_timeout: int = 25) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {
            "timeout": long_poll_timeout,
            "allowed_updates": ["message", "edited_message"],
        }
        if self._offset is not None:
            payload["offset"] = self._offset
        result = await self._call("getUpdates", payload)
        if not isinstance(result, list):
            raise TelegramAPIError(
                "Telegram getUpdates returned an unexpected response"
            )
        # Do not advance the offset here. The polling loop acknowledges each
        # update only after dispatch and send succeed, preventing message loss.
        return [item for item in result if isinstance(item, dict)]

    async def send_text(self, message: OutgoingText) -> None:
        payload: dict[str, Any] = {
            "chat_id": message.chat_id,
            "text": message.text,
        }
        if message.reply_to_message_id is not None:
            payload["reply_to_message_id"] = int(message.reply_to_message_id)
        await self._call("sendMessage", payload)

    async def acknowledge_update(self, message: IncomingMessage) -> None:
        # getUpdates offsets acknowledge updates; no separate ACK endpoint is needed.
        return None

    async def polling_loop(
        self, dispatcher: Any, *, idle_delay: float = 2.0
    ) -> None:
        """Fetch updates and dispatch them sequentially; retry transient failures."""
        while True:
            try:
                updates = await self.get_updates()
                for update in updates:
                    incoming = self._normalize(update)
                    if incoming is not None:
                        outgoing = await dispatcher.dispatch(incoming)
                        await self.send_text(outgoing)
                    update_id = update.get("update_id")
                    if isinstance(update_id, int) and not isinstance(update_id, bool):
                        self._offset = max(self._offset or 0, update_id + 1)
            except asyncio.CancelledError:
                raise
            except (TelegramAPIError, httpx.HTTPError):
                logger.exception("Telegram polling failed; retrying")
                await asyncio.sleep(idle_delay)
