"""Platform-neutral message models.

Adapters translate platform-specific update payloads into these models.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum


class MessageKind(StrEnum):
    TEXT = "text"
    VOICE = "voice"
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True, slots=True)
class IncomingMessage:
    platform: str
    user_id: str
    chat_id: str
    message_id: str
    kind: MessageKind
    text: str | None = None
    media_file_id: str | None = None
    received_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    reply_to_message_id: str | None = None

    def __post_init__(self) -> None:
        if not self.platform or not self.user_id or not self.chat_id:
            raise ValueError("platform, user_id, and chat_id are required")
        if self.kind is MessageKind.TEXT and not (self.text and self.text.strip()):
            raise ValueError("text messages must contain non-empty text")
        if self.kind is MessageKind.VOICE and not self.media_file_id:
            raise ValueError("voice messages must contain a media_file_id")


@dataclass(frozen=True, slots=True)
class OutgoingText:
    chat_id: str
    text: str
    reply_to_message_id: str | None = None
    metadata: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.chat_id:
            raise ValueError("chat_id is required")
        if not self.text or not self.text.strip():
            raise ValueError("outgoing text must not be empty")
