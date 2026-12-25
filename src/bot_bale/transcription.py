"""OpenAI-compatible speech-to-text adapter for downloaded voice messages."""
from __future__ import annotations

import os
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import httpx

from .models import IncomingMessage


class TranscriptionConfigurationError(RuntimeError):
    pass


class TranscriptionError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class VoiceFile:
    content: bytes
    filename: str
    content_type: str


VoiceDownloader = Callable[[str], Awaitable[VoiceFile]]


class OpenAICompatibleTranscriber:
    """Transcribe platform voice files through /audio/transcriptions.

    Audio is held in memory only for the request and is never persisted by this
    component. The downloader is supplied by the platform adapter.
    """

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        downloader: VoiceDownloader,
        language: str = "fa",
        timeout: float = 90.0,
        max_audio_bytes: int = 20 * 1024 * 1024,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not base_url.startswith(("https://", "http://")):
            raise TranscriptionConfigurationError("STT_API_BASE_URL must be an HTTP(S) URL")
        if not api_key.strip() or not model.strip():
            raise TranscriptionConfigurationError("STT_API_KEY and STT_MODEL are required")
        if max_audio_bytes < 1024:
            raise TranscriptionConfigurationError("STT_MAX_AUDIO_BYTES must be at least 1024")
        self._url = base_url.rstrip("/") + "/audio/transcriptions"
        self._key = api_key.strip()
        self._model = model.strip()
        self._downloader = downloader
        self._language = language.strip() or "fa"
        self._timeout = timeout
        self._max_audio_bytes = max_audio_bytes
        self._transport = transport

    @classmethod
    def from_env(cls, downloader: VoiceDownloader) -> "OpenAICompatibleTranscriber | None":
        base_url = os.getenv("STT_API_BASE_URL", "").strip()
        api_key = os.getenv("STT_API_KEY", "").strip()
        model = os.getenv("STT_MODEL", "").strip()
        if not any((base_url, api_key, model)):
            return None
        if not all((base_url, api_key, model)):
            raise TranscriptionConfigurationError(
                "Set STT_API_BASE_URL, STT_API_KEY, and STT_MODEL together"
            )
        try:
            max_bytes = int(os.getenv("STT_MAX_AUDIO_BYTES", str(20 * 1024 * 1024)))
        except ValueError as exc:
            raise TranscriptionConfigurationError("STT_MAX_AUDIO_BYTES must be an integer") from exc
        return cls(
            base_url=base_url,
            api_key=api_key,
            model=model,
            downloader=downloader,
            language=os.getenv("STT_LANGUAGE", "fa"),
            max_audio_bytes=max_bytes,
        )

    async def __call__(self, message: IncomingMessage) -> str:
        if not message.media_file_id:
            raise TranscriptionError("شناسه فایل صوتی در پیام وجود ندارد.")
        try:
            voice = await self._downloader(message.media_file_id)
        except Exception as exc:
            raise TranscriptionError("دانلود فایل صوتی از پیام‌رسان ناموفق بود.") from exc
        if not voice.content:
            raise TranscriptionError("فایل صوتی خالی است.")
        if len(voice.content) > self._max_audio_bytes:
            raise TranscriptionError(
                f"حجم فایل صوتی بیشتر از حد مجاز ({self._max_audio_bytes // (1024 * 1024)} مگابایت) است."
            )

        try:
            async with httpx.AsyncClient(
                timeout=self._timeout,
                transport=self._transport,
                follow_redirects=False,
            ) as client:
                response = await client.post(
                    self._url,
                    headers={"Authorization": f"Bearer {self._key}", "Accept": "application/json"},
                    data={"model": self._model, "language": self._language},
                    files={"file": (voice.filename, voice.content, voice.content_type)},
                )
                response.raise_for_status()
                payload = response.json()
        except httpx.TimeoutException as exc:
            raise TranscriptionError("زمان تبدیل فایل صوتی به پایان رسید؛ دوباره تلاش کن.") from exc
        except httpx.HTTPStatusError as exc:
            raise TranscriptionError(
                f"سرویس تبدیل گفتار خطای HTTP {exc.response.status_code} برگرداند."
            ) from exc
        except (httpx.RequestError, ValueError) as exc:
            raise TranscriptionError("ارتباط با سرویس تبدیل گفتار برقرار نشد یا پاسخ نامعتبر بود.") from exc

        text = payload.get("text") if isinstance(payload, dict) else None
        if not isinstance(text, str) or not text.strip():
            raise TranscriptionError("سرویس تبدیل گفتار متن قابل‌استفاده‌ای برنگرداند.")
        return text.strip()
