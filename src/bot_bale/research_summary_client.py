"""Read-only fetcher for the latest R&D summary published by AI_Signal_Engine."""
from __future__ import annotations

import json
import os
from urllib.parse import urlsplit

import httpx


DEFAULT_SUMMARY_URL = (
    "https://raw.githubusercontent.com/babakkhalili98-spec/"
    "AI_Signal_Engine/development/data/research/candle_baseline/latest_summary.json"
)


class ResearchSummaryError(Exception):
    pass


class ResearchSummaryClient:
    def __init__(self, url: str | None = None, *, transport=None,
                 timeout: float = 10.0, max_bytes: int = 2 * 1024 * 1024):
        self.url = (url or DEFAULT_SUMMARY_URL).strip()
        parsed = urlsplit(self.url)
        if parsed.scheme != "https" or parsed.netloc != "raw.githubusercontent.com" or parsed.username or parsed.password:
            raise ValueError("Research summary URL must use raw.githubusercontent.com HTTPS")
        self.transport = transport
        self.timeout = timeout
        self.max_bytes = max_bytes

    @classmethod
    def from_env(cls):
        return cls(os.getenv("RND_RESEARCH_SUMMARY_URL") or DEFAULT_SUMMARY_URL)

    async def latest(self) -> dict:
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout, transport=self.transport,
                follow_redirects=False,
            ) as client:
                async with client.stream("GET", self.url, headers={"Accept": "application/json"}) as response:
                    response.raise_for_status()
                    announced = response.headers.get("content-length")
                    if announced and int(announced) > self.max_bytes:
                        raise ResearchSummaryError("گزارش پژوهش از سقف حجم مجاز بزرگ‌تر است.")
                    chunks, size = [], 0
                    async for chunk in response.aiter_bytes():
                        size += len(chunk)
                        if size > self.max_bytes:
                            raise ResearchSummaryError("گزارش پژوهش از سقف حجم مجاز بزرگ‌تر است.")
                        chunks.append(chunk)
            payload = json.loads(b"".join(chunks))
        except ResearchSummaryError:
            raise
        except (httpx.HTTPError, ValueError, UnicodeDecodeError) as exc:
            raise ResearchSummaryError("گزارش تازه R&D در دسترس نیست یا قالب آن معتبر نیست.") from exc
        if not isinstance(payload, dict) or not isinstance(payload.get("summary"), dict):
            raise ResearchSummaryError("ساختار گزارش R&D معتبر نیست.")
        return payload


def format_rnd_summary(payload: dict) -> str:
    summary = payload["summary"]
    scope = payload.get("scope") or {}
    coverage = payload.get("coverage") or []
    valid = sum(1 for row in coverage if row.get("status") == "VALID")
    rejected = sum(1 for row in coverage if row.get("status") == "REJECTED")
    lines = [
        "گزارش آخرین پژوهش کندلی R&D",
        f"شناسه اجرا: {payload.get('run_id', 'نامشخص')}",
        f"زمان: {payload.get('created_at', 'نامشخص')}",
        f"دارایی‌ها: {len(scope.get('symbols', []))}",
        f"تایم‌فریم‌ها: {', '.join(scope.get('timeframes', []))}",
        f"جفت دارایی/تایم‌فریم معتبر: {valid}",
        f"جفت ردشده به‌علت کیفیت داده: {rejected}",
        f"ارزیابی‌ها: {summary.get('evaluations', 0)}",
        f"وضعیت DNA: {payload.get('dna_state', 'RESEARCH_ONLY')}",
        "روش: ارزیابی بازده آینده؛ بدون سفارش و بدون معامله شبیه‌سازی‌شده.",
        "این گزارش پژوهشی است و به‌معنی تأیید یا فعال‌سازی DNA نیست.",
        f"نامزدهای بررسی انسانی: {payload.get('review_candidate_count', 0)}",
        "برای انتقال هر مورد به DNA پژوهشی، گزارش کامل را بررسی کن و سپس فقط همان شناسه را با /rnd-approve تأیید کن.",
    ]
    conflict_report = payload.get("dna_conflict_report") or {}
    matches = conflict_report.get("matches") or []
    lines.extend(["", "بررسی تشابه و تعارض DNA:",
                  f"نامزدهای دارای تطبیق: {conflict_report.get('matched_candidates', 0)}",
                  f"تعداد موارد نیازمند بررسی: {len(matches)}"])
    for match in matches[:10]:
        lines.append(
            f"- {match.get('status')}: {match.get('proposal_id')} در برابر "
            f"{match.get('existing_proposal_id')} | {match.get('scope')}"
        )
    if matches:
        lines.append("این موارد خودکار وارد یا جایگزین DNA نمی‌شوند؛ مقایسه شواهد و تصمیم انسانی لازم است.")
    candidates = payload.get("review_candidates") or []
    for item in candidates[:5]:
        scope_item = item.get("scope") or {}
        metrics = item.get("metrics") or {}
        def split_line(name, title):
            values = metrics.get(name) or {}
            return (
                f"{title}: n={values.get('samples')}، میانگین={values.get('mean_forward_return')}، "
                f"میانه={values.get('median_forward_return')}، نرخ جهت درست={values.get('directional_hit_rate')}"
            )
        lines.extend([
            "",
            f"پیشنهاد {item.get('proposal_id', 'نامشخص')}",
            f"{scope_item.get('symbol')} | {scope_item.get('timeframe')} | {scope_item.get('direction')} | {scope_item.get('tool')} | افق {scope_item.get('horizon_bars')} کندل",
            split_line("train", "آموزش"),
            split_line("validation", "اعتبارسنجی"),
            split_line("oos", "آزمون خارج از نمونه"),
            "وضعیت: فقط نامزد بررسی؛ هنوز وارد DNA نشده است.",
        ])
    if payload.get("review_notice"):
        lines.extend(["", payload["review_notice"]])
    return "\n".join(lines)



def format_dna_report(payload: dict) -> str:
    """Plain-text, printer-friendly inventory of approved research DNA."""
    records = payload.get("research_dna_registry") or []
    lines = [
        "گزارش قابل چاپ DNA پژوهشی",
        f"شناسه آخرین اجرای R&D: {payload.get('run_id', 'نامشخص')}",
        f"تاریخ گزارش: {payload.get('created_at', 'نامشخص')}",
        f"تعداد موارد ثبت‌شده: {len(records)}",
        "",
        "سیاست: این موارد شواهد پژوهشی تأییدشده‌اند؛ فعال‌سازی عملیاتی یا تغییر امتیاز سیگنال محسوب نمی‌شوند.",
        "موارد مشابه یا متعارض جدید تا تأیید جداگانه، جایگزین رکورد قبلی نمی‌شوند.",
    ]
    if not records:
        lines.append("")
        lines.append("هنوز رکورد تأییدشده‌ای در DNA پژوهشی ثبت نشده است.")
    for record in records:
        scope = record.get("scope") or {}
        metrics = record.get("metrics") or {}
        oos = metrics.get("oos") or {}
        lines.extend([
            "",
            "-" * 32,
            f"شناسه: {record.get('proposal_id', 'نامشخص')}",
            f"دارایی: {scope.get('symbol', 'نامشخص')}",
            f"تایم‌فریم: {scope.get('timeframe', 'نامشخص')}",
            f"جهت: {scope.get('direction', 'نامشخص')}",
            f"الگو/ابزار: {scope.get('tool', 'نامشخص')}",
            f"افق: {scope.get('horizon_bars', 'نامشخص')} کندل",
            f"میانگین بازده OOS: {oos.get('mean_forward_return', 'نامشخص')}",
            f"میانه بازده OOS: {oos.get('median_forward_return', 'نامشخص')}",
            f"نرخ جهت درست OOS: {oos.get('directional_hit_rate', 'نامشخص')}",
            f"تعداد نمونه OOS: {oos.get('samples', 'نامشخص')}",
            f"تأییدکننده: {record.get('approved_by', 'نامشخص')}",
            f"تاریخ تأیید: {record.get('approved_at', 'نامشخص')}",
            f"وضعیت رکورد: {record.get('dna_status', 'ACTIVE')}",
            f"جایگزین‌شده با: {record.get('superseded_by', '-')}",
            f"وضعیت عملیاتی: {record.get('production_activation', 'ممنوع بدون تأیید جداگانه')}",
        ])
    return "\n".join(lines)
