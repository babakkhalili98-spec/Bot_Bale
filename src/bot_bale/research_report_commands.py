"""Read-only R&D report command for Bale and Telegram."""
from __future__ import annotations

from .commands import CommandRouter
from .research_summary_client import (
    ResearchSummaryClient, ResearchSummaryError, format_rnd_summary,
)


def register_rnd_report_command(
    router: CommandRouter,
    client: ResearchSummaryClient | None = None,
) -> None:
    summary_client = client or ResearchSummaryClient.from_env()

    async def handler(message) -> str:
        try:
            payload = await summary_client.latest()
        except ResearchSummaryError as exc:
            return f"گزارش R&D دریافت نشد: {exc}"
        return format_rnd_summary(payload)

    router.register("/rnd-report", handler)
