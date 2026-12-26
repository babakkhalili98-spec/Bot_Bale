"""Run the initial Bale polling bot locally."""
from __future__ import annotations

import logging
import os

from dotenv import load_dotenv

from .access_control import AccessPolicy
from .bale_adapter import BaleAdapter
from .assistant import OpenAICompatibleAssistant
from .commands import CommandRouter, help_command, whoami_command
from .core import MessageDispatcher
from .diagnostics import bot_status
from .engine_client import EngineClient
from .engine_snapshot import PublishedSnapshotClient
from .engine_commands import register_engine_commands
from .market_preferences import MarketPreferences
from .models import IncomingMessage
from .research_inbox import ResearchInbox, register_research_inbox_commands
from .research_report_commands import register_rnd_report_command
from .research_dna_approval import register_research_dna_approval_command
from .conversation import ConversationKey
from .sqlite_store import SQLiteConversationStore


async def start() -> None:
    load_dotenv()
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    # httpx logs full request URLs at INFO; Bale API URLs contain the bot token.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    token = os.getenv("BALE_BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("BALE_BOT_TOKEN is missing. Set it in your local .env file.")

    access_policy = AccessPolicy.from_env("bale")
    engine_client = EngineClient.from_env() if os.getenv("ENGINE_API_BASE_URL", "").strip() else None
    engine_data_client = engine_client or PublishedSnapshotClient.from_env()
    history_db_path = os.getenv("BOT_HISTORY_DB", "data/conversations.sqlite3")
    history_store = SQLiteConversationStore.from_env()
    research_inbox = ResearchInbox(history_db_path)
    market_preferences = MarketPreferences(history_db_path)
    assistant = OpenAICompatibleAssistant.from_env(history_store, engine_data_client)

    async def assistant_fallback(message: IncomingMessage) -> str:
        if assistant is not None:
            return await assistant(message)
        return (
            "دستیار هوش مصنوعی هنوز پیکربندی نشده است. برای فعال‌سازی پاسخ‌گویی، "
            "سه مقدار ASSISTANT_API_BASE_URL، ASSISTANT_API_KEY و ASSISTANT_MODEL "
            "را در فایل محلی .env تنظیم کن. فرمان‌های فهرست سیگنال و وضعیت انتشار از فایل عمومی موتور قابل استفاده‌اند؛ "
            "تحلیل تفصیلی، DNA و گزارش‌ها به API عملیاتی موتور نیاز دارند."
        )

    adapter = BaleAdapter(token)
    try:
        identity = await adapter.get_me()
        logging.getLogger(__name__).info(
            "Connected to Bale bot: username=%s id=%s",
            identity.get("username", "(not provided)"),
            identity.get("id", "(not provided)"),
        )
        router = CommandRouter(
            assistant_fallback,
            allowed_user_ids=access_policy.allowed_user_ids,
        )
        router.register("/start", help_command)
        router.register("/help", help_command)
        router.register("/whoami", whoami_command)

        async def forget_command(message: IncomingMessage) -> str:
            history_store.clear(ConversationKey(message.platform, message.chat_id, message.user_id))
            return "حافظه گفت‌وگوی همین حساب پاک شد."

        async def status_command(message: IncomingMessage) -> str:
            return bot_status("bale")

        router.register("/forget", forget_command)
        router.register("/bot-status", status_command)
        register_research_inbox_commands(router, research_inbox)
        register_engine_commands(router, engine_data_client, market_preferences)
        router.register("/markets", market_preferences.command)
        register_rnd_report_command(router)
        register_research_dna_approval_command(router)
        dispatcher = MessageDispatcher(text_handler=router)
        await adapter.polling_loop(dispatcher)
    finally:
        await adapter.close()
        history_store.close()
        research_inbox.close()
        market_preferences.close()
