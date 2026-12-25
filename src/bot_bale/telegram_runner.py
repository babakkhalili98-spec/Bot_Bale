"""Run the initial Telegram polling bot locally."""
from __future__ import annotations

import asyncio
import logging
import os

from dotenv import load_dotenv

from .assistant import OpenAICompatibleAssistant
from .commands import CommandRouter, help_command
from .core import MessageDispatcher
from .diagnostics import bot_status
from .engine_client import EngineClient
from .engine_commands import register_engine_commands
from .models import IncomingMessage
from .research_inbox import ResearchInbox
from .conversation import ConversationKey
from .sqlite_store import SQLiteConversationStore
from .transcription import OpenAICompatibleTranscriber
from .telegram_adapter import TelegramAdapter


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
    history_db_path = os.getenv("BOT_HISTORY_DB", "data/conversations.sqlite3")
    history_store = SQLiteConversationStore(history_db_path)
    research_inbox = ResearchInbox(history_db_path)
    assistant = OpenAICompatibleAssistant.from_env(history_store)

    async def assistant_fallback(message: IncomingMessage) -> str:
        if assistant is not None:
            return await assistant(message)
        return (
            "دستیار هوش مصنوعی هنوز پیکربندی نشده است. برای فعال‌سازی پاسخ‌گویی، "
            "سه مقدار ASSISTANT_API_BASE_URL، ASSISTANT_API_KEY و ASSISTANT_MODEL "
            "را در فایل محلی .env تنظیم کن. فرمان‌های اطلاعات موتور نیز فقط پس از "
            "راه‌اندازی API واقعی موتور فعال می‌شوند."
        )

    adapter = TelegramAdapter(token)
    try:
        identity = await adapter.get_me()
        logging.getLogger(__name__).info(
            "Connected to Telegram bot: username=%s id=%s",
            identity.get("username", "(not provided)"),
            identity.get("id", "(not provided)"),
        )
        router = CommandRouter(assistant_fallback)
        router.register("/start", help_command)
        router.register("/help", help_command)
        async def forget_command(message: IncomingMessage) -> str:
            history_store.clear(ConversationKey(message.platform, message.chat_id, message.user_id))
            return "حافظه گفت‌وگوی همین حساب پاک شد."
        router.register("/forget", forget_command)
        async def status_command(message: IncomingMessage) -> str:
            return bot_status("telegram")
        router.register("/bot-status", status_command)
        async def hypothesis_command(message: IncomingMessage) -> str:
            parts = (message.text or "").split(maxsplit=1)
            if len(parts) != 2:
                return "قالب فرمان: /hypothesis متن فرضیه پژوهشی"
            try:
                item_id = research_inbox.add(message.platform, message.chat_id, message.user_id, parts[1])
            except ValueError as exc:
                return str(exc)
            return (f"فرضیه با شناسه {item_id} در صندوق محلی ثبت شد و در وضعیت «در انتظار بررسی» است. " "این مورد هنوز به موتور تحلیل ارسال نشده است.")
        async def research_inbox_command(message: IncomingMessage) -> str:
            items = research_inbox.recent(message.platform, message.chat_id, message.user_id)
            if not items:
                return "صندوق فرضیه‌های پژوهشی شما خالی است."
            lines = ["فرضیه‌های ثبت‌شده شما (حداکثر ۱۰ مورد اخیر):"]
            for item_id, hypothesis, status, created_at in items:
                lines.append(f"#{item_id} | {status} | {created_at}\\n{hypothesis}")
            lines.append("وضعیت همه موارد محلی است؛ هنوز به موتور ارسال نشده‌اند.")
            return "\\n\\n".join(lines)
        router.register("/hypothesis", hypothesis_command)
        router.register("/research-inbox", research_inbox_command)
        register_engine_commands(router, engine_client)
        transcriber = OpenAICompatibleTranscriber.from_env(adapter.download_voice)
        dispatcher = MessageDispatcher(text_handler=router, voice_transcriber=transcriber)
        await adapter.polling_loop(dispatcher)
    finally:
        await adapter.close()
        history_store.close()
        research_inbox.close()
