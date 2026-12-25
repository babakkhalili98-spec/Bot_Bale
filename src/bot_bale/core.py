"""Platform-independent message dispatching."""

from collections.abc import Awaitable, Callable

from .models import IncomingMessage, MessageKind, OutgoingText
from .transcription import TranscriptionError

TextHandler = Callable[[IncomingMessage], Awaitable[str]]
VoiceTranscriber = Callable[[IncomingMessage], Awaitable[str]]


class MessageDispatcher:
    def __init__(
        self,
        text_handler: TextHandler,
        voice_transcriber: VoiceTranscriber | None = None,
    ) -> None:
        self._text_handler = text_handler
        self._voice_transcriber = voice_transcriber

    async def dispatch(self, message: IncomingMessage) -> OutgoingText:
        if message.kind is MessageKind.TEXT:
            prompt = message.text or ""
        elif message.kind is MessageKind.VOICE:
            if self._voice_transcriber is None:
                return OutgoingText(
                    chat_id=message.chat_id,
                    text="در حال حاضر تبدیل پیام صوتی به متن فعال نیست.",
                    reply_to_message_id=message.message_id,
                )
            try:
                prompt = await self._voice_transcriber(message)
            except TranscriptionError as exc:
                return OutgoingText(
                    chat_id=message.chat_id,
                    text=f\"تبدیل پیام صوتی انجام نشد: {exc}\",
                    reply_to_message_id=message.message_id,
                )
        else:
            return OutgoingText(
                chat_id=message.chat_id,
                text="این نوع پیام پشتیبانی نمی‌شود. لطفاً متن یا پیام صوتی بفرستید.",
                reply_to_message_id=message.message_id,
            )

        answer = await self._text_handler(
            IncomingMessage(
                platform=message.platform,
                user_id=message.user_id,
                chat_id=message.chat_id,
                message_id=message.message_id,
                kind=MessageKind.TEXT,
                text=prompt,
                received_at=message.received_at,
                reply_to_message_id=message.reply_to_message_id,
            )
        )
        return OutgoingText(
            chat_id=message.chat_id,
            text=answer,
            reply_to_message_id=message.message_id,
        )
