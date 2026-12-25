"""Owner-only approval bridge for importing one R&D candidate into research DNA."""
from __future__ import annotations

import base64
import json
import os
import re
from datetime import datetime, timezone
from urllib.parse import quote

import httpx

from .commands import CommandRouter
from .research_summary_client import ResearchSummaryClient, ResearchSummaryError


PROPOSAL_ID = re.compile(r"^[a-f0-9]{16}$")
REPOSITORY = "babakkhalili98-spec/AI_Signal_Engine"


class ResearchDNAApprovalClient:
    def __init__(self, token: str | None = None, *, transport=None, timeout: float = 12.0):
        self.token = (token if token is not None else os.getenv("AI_SIGNAL_ENGINE_GITHUB_TOKEN", "")).strip()
        self.transport = transport
        self.timeout = timeout

    async def approve(self, proposal_id: str, *, approved_by: str) -> str:
        if not PROPOSAL_ID.fullmatch(proposal_id):
            raise ValueError("شناسه پیشنهاد معتبر نیست.")
        if not self.token:
            raise RuntimeError(
                "اتصال امن ثبت تأیید هنوز روی میزبان ربات تنظیم نشده است؛ "
                "AI_SIGNAL_ENGINE_GITHUB_TOKEN لازم است."
            )
        path = f"data/research/dna_approvals/{proposal_id}.json"
        url = f"https://api.github.com/repos/{REPOSITORY}/contents/{quote(path, safe='/')}"
        payload = {
            "proposal_id": proposal_id,
            "decision": "APPROVE_RESEARCH_DNA",
            "approved_by": approved_by,
            "approved_at": datetime.now(timezone.utc).isoformat(),
        }
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self.token}",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        body = {
            "message": f"research: approve DNA evidence {proposal_id}",
            "content": base64.b64encode(
                json.dumps(payload, indent=2).encode("utf-8")
            ).decode("ascii"),
            "branch": "development",
        }
        async with httpx.AsyncClient(
            timeout=self.timeout, transport=self.transport, follow_redirects=False
        ) as client:
            response = await client.put(url, headers=headers, json=body)
        if response.status_code in (200, 201):
            return proposal_id
        if response.status_code == 422:
            raise RuntimeError("برای این پیشنهاد قبلاً درخواست ثبت شده یا شناسه تکراری است.")
        if response.status_code in (401, 403):
            raise RuntimeError("توکن GitHub مجوز نوشتن در شاخه development را ندارد.")
        raise RuntimeError(f"ثبت تأیید انجام نشد (HTTP {response.status_code}).")


def register_research_dna_approval_command(
    router: CommandRouter,
    summary_client: ResearchSummaryClient | None = None,
    approval_client: ResearchDNAApprovalClient | None = None,
) -> None:
    summaries = summary_client or ResearchSummaryClient.from_env()
    approvals = approval_client or ResearchDNAApprovalClient()

    async def handler(message) -> str:
        words = (message.text or "").split()
        if len(words) != 2 or not PROPOSAL_ID.fullmatch(words[1]):
            return "روش استفاده: /rnd-approve شناسه_۱۶_رقمی_پیشنهاد"
        proposal_id = words[1]
        try:
            report = await summaries.latest()
        except ResearchSummaryError as exc:
            return f"گزارش R&D دریافت نشد؛ تأیید انجام نشد: {exc}"
        candidates = {
            row.get("proposal_id"): row
            for row in report.get("review_candidates", [])
            if isinstance(row, dict)
        }
        if proposal_id not in candidates:
            return "این شناسه در گزارش جاری R&D وجود ندارد؛ هیچ تغییری ثبت نشد."
        try:
            await approvals.approve(
                proposal_id, approved_by=f"{message.platform}:authorized_owner"
            )
        except (RuntimeError, ValueError) as exc:
            return f"تأیید در DNA پژوهشی ثبت نشد: {exc}"
        return (
            f"تأیید پیشنهاد {proposal_id} ثبت شد. پس از اجرای گردش‌کار GitHub، "
            "شواهد آن فقط به مخزن DNA پژوهشی منتقل می‌شود؛ امتیازها و DNA عملیاتی "
            "همچنان غیرفعال می‌مانند."
        )

    router.register("/rnd-approve", handler)
