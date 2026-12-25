"""Platform-independent text-only message dispatching."""

from collections.abc import Awaitable, Callable

from .models import IncomingMessage, MessageKind, OutgoingText

TextHandler = Callable[[IncomingMessage], Awaitable[str]]


class MessageDispatcher:
    def __init__(self, text_handler: TextHandler) -> None:
        self._text_handler = text_handler

    async def dispatch(self, message: IncomingMessage) -> OutgoingText:
        if message.kind is not MessageKind.TEXT:
            return OutgoingText(
                chat_id=message.chat_id,
                text="این نوع پیام پشتیبانی نمی‌شود. لطفاً پیام متنی ارسال کنید.",
                reply_to_message_id=message.message_id,
            )

        answer = await self._text_handler(message)
        return OutgoingText(
            chat_id=message.chat_id,
            text=answer,
            reply_to_message_id=message.message_id,
        )
