"""Read-only engine-backed bot commands.

The routes remain provisional until AI_Signal_Engine publishes the contract.
"""
from __future__ import annotations

import json
from collections.abc import Callable

from .commands import CommandRouter
from .engine_client import EngineClient, EngineClientError
from .report_formatter import format_performance_report
from .market_preferences import filter_signals
from .signal_formatter import format_signal, format_signal_list


def _render(label: str, response) -> str:
    if label == "گزارش عملکرد موتور":
        payload = format_performance_report(response.data)
    else:
        payload = json.dumps(response.data, ensure_ascii=False, indent=2, default=str)
    if len(payload) > 3500:
        payload = payload[:3500] + "\n… (ادامه داده در خروجی کوتاه‌شده نمایش داده نشد)"
    lines = [label, f"نسخه API: {response.api_version}"]
    if response.data_timestamp:
        lines.append(f"زمان داده: {response.data_timestamp}")
    if response.request_id:
        lines.append(f"شناسه درخواست: {response.request_id}")
    lines.append(payload)
    return "\n".join(lines)


class EngineCommandService:
    def __init__(self, client: EngineClient | None, preferences=None) -> None:
        self._client = client
        self._preferences = preferences

    async def _request(self, operation: Callable, label: str, *args, **kwargs) -> str:
        if self._client is None:
            return (
                "اتصال موتور هنوز پیکربندی نشده است. "
                "ENGINE_API_BASE_URL در فایل محلی .env تنظیم نشده؛ "
                "هیچ داده‌ای از موتور دریافت نشده است."
            )
        try:
            result = await operation(*args, **kwargs)
        except EngineClientError as exc:
            return f"دریافت اطلاعات از موتور ناموفق بود: {exc}"
        return _render(label, result)

    async def status(self, message) -> str:
        return await self._request(self._client.health, "وضعیت موتور") if self._client else await self._request(None, "وضعیت موتور")

    async def signals(self, message) -> str:
        parts = (message.text or "").split()
        if len(parts) > 3:
            return "قالب فرمان: /signals [SYMBOL] [LIMIT]"
        params = {}
        if len(parts) >= 2:
            params["symbol"] = parts[1].upper()
        if len(parts) == 3:
            try:
                limit = int(parts[2])
            except ValueError:
                return "تعداد باید عدد صحیح بین 1 تا 50 باشد."
            if not 1 <= limit <= 50:
                return "تعداد باید بین 1 تا 50 باشد."
            params["limit"] = limit
        operation = self._client.signals if self._client else None
        if not operation:
            return await self._request(None, "فهرست سیگنال‌ها")
        if self._preferences is None:
            return "تنظیمات بازار در دسترس نیست؛ نمایش سیگنال متوقف شد."
        try:
            response = await operation(**params)
            data = filter_signals(response.data, self._preferences.enabled(message))
            from dataclasses import replace
            if isinstance(data, list):
                return format_signal_list(data, generated_at=response.data_timestamp)
            return _render("فهرست سیگنال‌ها", replace(response, data=data))
        except (EngineClientError, ValueError) as exc:
            return f"نمایش سیگنال‌ها ممکن نیست: {exc}"

    async def signal(self, message) -> str:
        parts = (message.text or "").split()
        if len(parts) != 2:
            return "قالب فرمان: /signal SIGNAL_ID"
        operation = self._client.signal if self._client else None
        if operation is None:
            return await self._request(None, "جزئیات سیگنال")
        try:
            response = await operation(parts[1])
        except EngineClientError as exc:
            return f"دریافت اطلاعات از موتور ناموفق بود: {exc}"
        if isinstance(response.data, dict) and (response.data.get("signal_id") or response.data.get("report_id")):
            return format_signal(response.data, generated_at=response.data_timestamp)
        return _render("جزئیات سیگنال", response)

    async def analysis(self, message) -> str:
        parts = (message.text or "").split()
        if len(parts) not in (2, 3):
            return "قالب فرمان: /analysis SYMBOL [TIMEFRAME]"
        params = {"symbol": parts[1].upper()}
        if len(parts) == 3:
            params["timeframe"] = parts[2].lower()
        operation = self._client.analyses if self._client else None
        return await self._request(operation, "تحلیل آماده موتور", **params) if operation else await self._request(None, "تحلیل آماده موتور")

    async def dna(self, message) -> str:
        parts = (message.text or "").split()
        if len(parts) != 2:
            return "قالب فرمان: /dna SYMBOL"
        operation = self._client.asset_dna if self._client else None
        return await self._request(operation, "DNA دارایی", parts[1].upper()) if operation else await self._request(None, "DNA دارایی")

    async def report(self, message) -> str:
        parts = (message.text or "").split()
        if len(parts) > 2:
            return "قالب فرمان: /report [yesterday|week|month|3m|6m|year]"
        aliases = {
            "yesterday": "yesterday", "day": "yesterday", "روز": "yesterday", "دیروز": "yesterday",
            "week": "week", "هفته": "week", "هفتگی": "week",
            "month": "month", "ماه": "month", "ماهانه": "month",
            "3m": "3m", "3mo": "3m", "سه‌ماه": "3m", "سهماهه": "3m",
            "6m": "6m", "6mo": "6m", "شش‌ماه": "6m", "ششماهه": "6m",
            "year": "year", "سال": "year", "سالانه": "year",
        }
        if len(parts) == 2:
            requested = parts[1].casefold()
            if requested not in aliases:
                return (
                    "بازه گزارش معتبر نیست. مقادیر مجاز: yesterday، week، month، "
                    "3m، 6m و year."
                )
            params = {"period": aliases[requested]}
        else:
            params = {}
        operation = self._client.performance_report if self._client else None
        return await self._request(operation, "گزارش عملکرد موتور", **params) if operation else await self._request(None, "گزارش عملکرد موتور")

    async def research(self, message) -> str:
        parts = (message.text or "").split()
        if len(parts) > 2:
            return "قالب فرمان: /research [STATUS]"
        params = {"status": parts[1].lower()} if len(parts) == 2 else {}
        operation = self._client.research if self._client else None
        return await self._request(operation, "پژوهش‌های موتور", **params) if operation else await self._request(None, "پژوهش‌های موتور")


def register_engine_commands(router: CommandRouter, client: EngineClient | None, preferences=None) -> EngineCommandService:
    service = EngineCommandService(client, preferences)
    router.register("/engine-status", service.status)
    router.register("/signals", service.signals)
    router.register("/signal", service.signal)
    router.register("/analysis", service.analysis)
    router.register("/dna", service.dna)
    router.register("/report", service.report)
    router.register("/research", service.research)
    return service
