"""Bounded conversation context, separate from authoritative engine data."""

from collections import deque
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ConversationKey:
    platform: str
    chat_id: str
    user_id: str


@dataclass(frozen=True, slots=True)
class Turn:
    user_text: str
    assistant_text: str


class ConversationStore(Protocol):
    def recent(self, key: ConversationKey) -> tuple[Turn, ...]: ...

    def append(self, key: ConversationKey, turn: Turn) -> None: ...

    def clear(self, key: ConversationKey) -> None: ...


class InMemoryConversationStore:
    """Temporary store; history is lost on restart. Not a source of engine facts."""

    def __init__(self, max_turns: int = 10) -> None:
        if max_turns < 1:
            raise ValueError("max_turns must be positive")
        self._max_turns = max_turns
        self._history: dict[ConversationKey, deque[Turn]] = {}

    def recent(self, key: ConversationKey) -> tuple[Turn, ...]:
        return tuple(self._history.get(key, ()))

    def append(self, key: ConversationKey, turn: Turn) -> None:
        if key not in self._history:
            self._history[key] = deque(maxlen=self._max_turns)
        self._history[key].append(turn)

    def clear(self, key: ConversationKey) -> None:
        self._history.pop(key, None)
