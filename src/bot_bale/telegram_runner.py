"""Run the initial Telegram polling bot locally."""
from __future__ import annotations

import asyncio
import logging
import os

from dotenv import load_dotenv

from .commands import CommandRouter, help_command
from .core import MessageDispatcher
from .models import IncomingMessage
from .telegram_adapter import TelegramAdapter


async def fallback(message: IncomingMessage) -> str:
    return (
        "پیامت دریافت شد. اتصال اولیه تلگرام فعال است.\\n"
        "دستیار هوشمند و اتصال به موتور در مراحل بعدی اضافه می‌شوند."
    )


async def start() -> None:
    load_dotenv()
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN is missing. Set it in your local .env file."
        )

    adapter = TelegramAdapter(token)
    try:
        identity = await adapter.get_me()
        # Log only non-secret identity fields; never log token or API URL.
        logging.getLogger(__name__).info(
            "Connected to Telegram bot: username=%s id=%s",
            identity.get("username", "(not provided)"),
            identity.get("id", "(not provided)"),
        )
        router = CommandRouter(fallback)
        router.register("/start", help_command)
        router.register("/help", help_command)
        dispatcher = MessageDispatcher(text_handler=router)
        await adapter.polling_loop(dispatcher)
    finally:
        await adapter.close()


def main() -> None:
    try:
        asyncio.run(start())
    except KeyboardInterrupt:
        print("Telegram bot stopped.")


if __name__ == "__main__":
    main()
