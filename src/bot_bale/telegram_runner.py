"""Run the initial Telegram polling bot locally."""
from __future__ import annotations

import asyncio
import logging
import os

from dotenv import load_dotenv

from .commands import CommandRouter, help_command
from .core import MessageDispatcher
from .engine_client import EngineClient
from .engine_commands import register_engine_commands
from .models import IncomingMessage
from .telegram_adapter import TelegramAdapter


async def fallback(message: IncomingMessage) -> str:
    return (
        "پیامت دریافت شد. برای دریافت اطلاعات موتور از فرمان‌های /signals، "
        "/analysis و /engine-status استفاده کنید."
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

    engine_client = EngineClient.from_env() if os.getenv("ENGINE_API_BASE_URL", "").strip() else None
    adapter = TelegramAdapter(token)
    try:
        identity = await adapter.get_me()
        logging.getLogger(__name__).info(
            "Connected to Telegram bot: username=%s id=%s",
            identity.get("username", "(not provided)"),
            identity.get("id", "(not provided)"),
        )
        router = CommandRouter(fallback)
        router.register("/start", help_command)
        router.register("/help", help_command)
        register_engine_commands(router, engine_client)
        dispatcher = MessageDispatcher(text_handler=router)
        await adapter.polling_loop(dispatcher)
    finally:
        await adapter.close()
