"""Telegram Bot API long-polling adapter.

Uses the Bot API directly over HTTPS. No token is hard-coded or logged.
"""
from __future__ import annotations

import asyncio
import logging
import mimetypes
from pathlib import PurePosixPath
from urllib.parse import quote
from datetime import datetime, timezone
from typing import Any

import httpx

from .models import IncomingMessage, MessageKind, OutgoingText
from .time_utils import normalize_timestamp
from .transcription import VoiceFile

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
        voice = message.get("voice")
        if isinstance(text, str) and text.strip():
            kind, media_id = MessageKind.TEXT, None
        elif isinstance(voice, dict) and voice.get("file_id"):
            kind, media_id, text = (
                MessageKind.VOICE,
                str(voice["file_id"]),
                None,
            )
        else:
            kind, media_id, text = MessageKind.UNSUPPORTED, None, None

        reply = message.get("reply_to_message") or {}
        reply_id = reply.get("message_id")
        return IncomingMessage(
            platform="telegram",
            user_id=str(user_id),
            chat_id=str(chat_id),
            message_id=str(message_id),
            kind=kind,
            text=text,
            media_file_id=media_id,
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
        updates = [item for item in result if isinstance(item, dict)]
        if updates:
            ids = [
                item.get("update_id")
                for item in updates
                if isinstance(item.get("update_id"), int)
            ]
            if ids:
                self._offset = max(ids) + 1
        return updates

    async def download_voice(self, file_id: str, *, max_bytes: int = 20 * 1024 * 1024) -> VoiceFile:
        """Download a voice attachment into bounded memory; never write it to disk."""
        if not file_id or max_bytes < 1:
            raise TelegramAPIError("Invalid voice file request")
        metadata = await self._call("getFile", {"file_id": file_id})
        if not isinstance(metadata, dict) or not isinstance(metadata.get("file_path"), str):
            raise TelegramAPIError("File metadata did not contain file_path")
        file_path = metadata["file_path"]
        parsed_path = PurePosixPath(file_path)
        if parsed_path.is_absolute() or any(part in {"..", "."} for part in parsed_path.parts):
            raise TelegramAPIError("Unsafe file path returned by platform")
        reported_size = metadata.get("file_size")
        if isinstance(reported_size, int) and reported_size > max_bytes:
            raise TelegramAPIError("Voice file exceeds the configured size limit")
        encoded_path = quote(file_path, safe="/")
        url = f"{self._base}/file/bot{self._token}/{encoded_path}"
        chunks: list[bytes] = []
        total = 0
        try:
            async with self._client.stream("GET", url) as response:
                response.raise_for_status()
                length = response.headers.get("content-length")
                if length and int(length) > max_bytes:
                    raise TelegramAPIError("Voice file exceeds the configured size limit")
                async for chunk in response.aiter_bytes():
                    total += len(chunk)
                    if total > max_bytes:
                        raise TelegramAPIError("Voice file exceeds the configured size limit")
                    chunks.append(chunk)
        except TelegramAPIError:
            raise
        except (httpx.HTTPError, ValueError) as exc:
            raise TelegramAPIError("Voice file download failed") from exc
        filename = parsed_path.name or "voice.ogg"
        content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        return VoiceFile(b"".join(chunks), filename, content_type)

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
                    if incoming is None:
                        continue
                    outgoing = await dispatcher.dispatch(incoming)
                    await self.send_text(outgoing)
            except asyncio.CancelledError:
                raise
            except (TelegramAPIError, httpx.HTTPError):
                logger.exception("Telegram polling failed; retrying")
                await asyncio.sleep(idle_delay)
