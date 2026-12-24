"""Contracts implemented by Bale and Telegram transport adapters."""

from typing import Protocol, runtime_checkable

from .models import IncomingMessage, OutgoingText


@runtime_checkable
class MessagingAdapter(Protocol):
    platform_name: str

    async def send_text(self, message: OutgoingText) -> None:
        """Send a plain text response to a platform chat."""

    async def acknowledge_update(self, message: IncomingMessage) -> None:
        """Acknowledge an update when required by the platform transport."""
