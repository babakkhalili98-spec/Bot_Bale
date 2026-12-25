"""Platform-neutral commands. Unknown input is left to the assistant."""

from collections.abc import Awaitable, Callable

from .models import IncomingMessage

Handler = Callable[[IncomingMessage], Awaitable[str]]


class CommandRouter:
    def __init__(self, fallback: Handler) -> None:
        self._fallback = fallback
        self._commands: dict[str, Handler] = {}

    def register(self, command: str, handler: Handler) -> None:
        if not command.startswith("/") or len(command) < 2 or any(c.isspace() for c in command):
            raise ValueError("command must be a slash-prefixed word")
        key = command.casefold()
        if key in self._commands:
            raise ValueError("command already registered")
        self._commands[key] = handler

    async def __call__(self, message: IncomingMessage) -> str:
        words = (message.text or "").split(maxsplit=1)
        if words:
            command_name = words[0].split("@", 1)[0].casefold()
            handler = self._commands.get(command_name)
            if handler is not None:
                return await handler(message)
        return await self._fallback(message)


async def help_command(message: IncomingMessage) -> str:
    return (
        "راهنمای ربات\n"
        "پیام متنی بفرستید یا از فرمان /help استفاده کنید.\n"
        "فرمان‌ها: /help، /forget، /bot-status، /engine-status، /signals [SYMBOL] [LIMIT]، /signal [ID]، "
        "/analysis [SYMBOL] [TIMEFRAME]، /dna [SYMBOL]، /report [PERIOD]، /research [STATUS]، /hypothesis [TEXT]، /research-inbox، /clear-research-inbox و /rnd-report.\n"
        "بازه‌های گزارش: yesterday، week، month، 3m، 6m و year.\n"
        "برای پاک‌کردن حافظه گفت‌وگوی خود از /forget استفاده کنید."
    )
