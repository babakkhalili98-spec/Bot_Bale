"""Non-sensitive runtime configuration diagnostics."""
from __future__ import annotations

import os


def _configured(*names: str) -> bool:
    return all(os.getenv(name, "").strip() for name in names)


def bot_status(platform: str) -> str:
    """Report readiness flags only; never reveal tokens, keys, or endpoint URLs."""
    assistant = _configured("ASSISTANT_API_BASE_URL", "ASSISTANT_API_KEY", "ASSISTANT_MODEL")
    stt = _configured("STT_API_BASE_URL", "STT_API_KEY", "STT_MODEL")
    engine = _configured("ENGINE_API_BASE_URL")
    token_name = "BALE_BOT_TOKEN" if platform == "bale" else "TELEGRAM_BOT_TOKEN"
    history = bool(os.getenv("BOT_HISTORY_DB", "data/conversations.sqlite3").strip())
    history_limit = os.getenv("BOT_HISTORY_MAX_TURNS", "10").strip()
    if not history_limit.isdigit() or not 1 <= int(history_limit) <= 100:
        history_limit = "تنظیم نامعتبر"
    lines = [
        "وضعیت پیکربندی ربات",
        f"پلتفرم: {platform}",
        f"توکن پلتفرم: {'تنظیم شده' if _configured(token_name) else 'تنظیم نشده'}",
        f"دستیار متنی: {'متغیرها تنظیم شده؛ اتصال زنده آزمایش نشده' if assistant else 'نیازمند تنظیم سه متغیر'}",
        f"تبدیل گفتار به متن: {'متغیرها تنظیم شده؛ اتصال زنده آزمایش نشده' if stt else 'غیرفعال؛ نیازمند تنظیم سه متغیر'}",
        f"آدرس API موتور: {'تنظیم شده؛ اتصال واقعی هنوز باید تأیید شود' if engine else 'تنظیم نشده'}",
        f"ذخیره سابقه مکالمه: {'فعال با SQLite' if history else 'مسیر پایگاه داده تنظیم نشده'}",
        f"سقف تاریخچه هر کاربر: {history_limit} نوبت",
        "هیچ کلید، توکن یا نشانی سرویس در این گزارش نمایش داده نمی‌شود.",
    ]
    return "\n".join(lines)
