"""Platform-neutral command routing with optional fail-closed access control."""
from collections.abc import Awaitable, Callable
import logging

from .models import IncomingMessage

Handler = Callable[[IncomingMessage], Awaitable[str]]

logger = logging.getLogger(__name__)


class CommandRouter:
    def __init__(
        self,
        fallback: Handler,
        *,
        allowed_user_ids: set[str] | frozenset[str] | None = None,
        public_commands: set[str] | frozenset[str] = frozenset({"/start", "/help", "/whoami"}),
    ) -> None:
        self._fallback = fallback
        self._commands: dict[str, Handler] = {}
        self._access_control_enabled = allowed_user_ids is not None
        self._allowed_user_ids = frozenset(str(value) for value in (allowed_user_ids or set()))
        self._public_commands = frozenset(command.casefold() for command in public_commands)

    def register(self, command: str, handler: Handler) -> None:
        if not command.startswith("/") or len(command) < 2 or any(c.isspace() for c in command):
            raise ValueError("command must be a slash-prefixed word")
        key = command.casefold()
        if key in self._commands:
            raise ValueError("command already registered")
        self._commands[key] = handler

    async def __call__(self, message: IncomingMessage) -> str:
        words = (message.text or "").split(maxsplit=1)
        command_name = words[0].split("@", 1)[0].casefold() if words else ""
        if self._access_control_enabled:
            is_public = command_name in self._public_commands
            is_owner = bool(self._allowed_user_ids) and str(message.user_id) in self._allowed_user_ids
            if not is_public and not is_owner:
                return (
                    "دسترسی این ربات محدود به مالک مجاز است. "
                    "برای دریافت شناسه حساب خود از /whoami استفاده کنید؛ "
                    "تا زمان ثبت شناسه مالک، فقط راهنما و شناسه قابل مشاهده است."
                )
        handler = self._commands.get(command_name)
        logger.info("Message routing: command=%s registered=%s", command_name or "<text>", handler is not None)
        if handler is not None:
            return await handler(message)
        return await self._fallback(message)


async def help_command(message: IncomingMessage) -> str:
    return (
        "راهنمای ربات\n"
        "برای مشاهده شناسه حساب از /whoami استفاده کنید.\n"
        "انتخاب بازارهای نمایش سیگنال: /markets؛ نمونه: /markets forex off یا /markets forex on.\n"
        "فرمان‌ها: /help، /whoami، /forget، /bot-status، /engine-status، /signals [SYMBOL] [LIMIT]، /signal [ID]، "
        "/analysis [SYMBOL] [TIMEFRAME]، /dna [SYMBOL]، /report [PERIOD]، /research [STATUS]، /hypothesis [TEXT]، /research-inbox، /clear-research-inbox و /rnd-report، /rnd-approve [PROPOSAL_ID]، /rnd-replace [NEW_ID] [OLD_ID].\n"
        "بازه‌های گزارش: yesterday، week، month، 3m، 6m و year.\n"
        "برای پاک‌کردن حافظه گفت‌وگوی خود از /forget استفاده کنید."
    )


async def whoami_command(message: IncomingMessage) -> str:
    return (
        "شناسه‌های این گفت‌وگو برای تنظیم دسترسی مالک:\n"
        f"Platform: {message.platform}\n"
        f"User ID: {message.user_id}\n"
        f"Chat ID: {message.chat_id}\n"
        "این شناسه‌ها را فقط در فایل محلی .env خود وارد کنید؛ در چت یا GitHub منتشر نکنید."
    )
