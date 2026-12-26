"""Read-only adapter for the engine's GitHub-published signal snapshot.

This is an interim bridge, not a live API. The snapshot is refreshed by the
engine's scheduled GitHub Actions workflow and contains published signals only.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from urllib.parse import urlsplit

import httpx

from .engine_client import (
    EngineClientError,
    EngineConfigurationError,
    EngineResponse,
    EngineResponseError,
    EngineTransportError,
)


DEFAULT_SNAPSHOT_URL = (
    "https://raw.githubusercontent.com/"
    "babakkhalili98-spec/AI_Signal_Engine/development/published/latest_signals.json"
)


class PublishedSnapshotClient:
    """GET-only consumer of the engine's public, versioned publication file."""

    def __init__(
        self,
        url: str = DEFAULT_SNAPSHOT_URL,
        *,
        timeout: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
        max_response_bytes: int = 2 * 1024 * 1024,
    ) -> None:
        parsed = urlsplit(url.strip()) if isinstance(url, str) else None
        if (
            parsed is None
            or parsed.scheme != "https"
            or parsed.hostname != "raw.githubusercontent.com"
            or not parsed.path.endswith("/published/latest_signals.json")
            or parsed.query
            or parsed.fragment
            or parsed.username is not None
            or parsed.password is not None
        ):
            raise EngineConfigurationError(
                "Snapshot URL must be a raw.githubusercontent.com published/latest_signals.json URL"
            )
        if timeout <= 0 or max_response_bytes < 1024:
            raise EngineConfigurationError("Invalid snapshot client limits")
        self._url = url.strip()
        self._timeout = timeout
        self._transport = transport
        self._max_response_bytes = max_response_bytes

    @classmethod
    def from_env(cls, *, transport: httpx.AsyncBaseTransport | None = None):
        return cls(
            os.getenv("ENGINE_SNAPSHOT_URL", DEFAULT_SNAPSHOT_URL),
            timeout=float(os.getenv("ENGINE_SNAPSHOT_TIMEOUT", "10")),
            transport=transport,
        )

    async def close(self) -> None:
        return None

    async def _load(self) -> dict:
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout,
                transport=self._transport,
                follow_redirects=False,
            ) as client:
                async with client.stream("GET", self._url, headers={"Accept": "application/json"}) as response:
                    response.raise_for_status()
                    size = response.headers.get("content-length")
                    if size:
                        try:
                            if int(size) > self._max_response_bytes:
                                raise EngineResponseError("Engine snapshot exceeds size limit")
                        except ValueError as exc:
                            raise EngineResponseError("Engine snapshot has invalid Content-Length") from exc
                    chunks = []
                    total = 0
                    async for chunk in response.aiter_bytes():
                        total += len(chunk)
                        if total > self._max_response_bytes:
                            raise EngineResponseError("Engine snapshot exceeds size limit")
                        chunks.append(chunk)
            payload = json.loads(b"".join(chunks))
        except EngineClientError:
            raise
        except httpx.TimeoutException as exc:
            raise EngineTransportError("Engine snapshot request timed out") from exc
        except httpx.HTTPStatusError as exc:
            raise EngineTransportError(f"Engine snapshot returned HTTP {exc.response.status_code}") from exc
        except httpx.RequestError as exc:
            raise EngineTransportError("Could not reach the engine publication snapshot") from exc
        except (ValueError, UnicodeDecodeError) as exc:
            raise EngineResponseError("Engine snapshot is not valid JSON") from exc

        if not isinstance(payload, dict):
            raise EngineResponseError("Engine snapshot must be a JSON object")
        if payload.get("schema_version") != 1 or payload.get("engine") != "AI_Signal_Engine":
            raise EngineResponseError("Unsupported engine snapshot schema")
        if payload.get("mode") != "signal_only" or payload.get("execution_allowed") is not False:
            raise EngineResponseError("Engine snapshot violates the read-only signal-only contract")
        if not isinstance(payload.get("generated_at_utc"), str):
            raise EngineResponseError("Engine snapshot timestamp is missing")
        if not isinstance(payload.get("signals"), list):
            raise EngineResponseError("Engine snapshot signals must be a list")
        if payload.get("signal_count") != len(payload["signals"]):
            raise EngineResponseError("Engine snapshot signal_count does not match signals")
        if any(not isinstance(item, dict) for item in payload["signals"]):
            raise EngineResponseError("Engine snapshot contains an invalid signal record")
        return payload

    async def health(self) -> EngineResponse:
        snapshot = await self._load()
        generated = snapshot["generated_at_utc"]
        try:
            parsed = datetime.fromisoformat(generated.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            age_seconds = max(0, int((datetime.now(timezone.utc) - parsed.astimezone(timezone.utc)).total_seconds()))
        except ValueError as exc:
            raise EngineResponseError("Engine snapshot timestamp is invalid") from exc
        if snapshot.get("scan_status") == "error":
            status = "scan_error"
        elif age_seconds > 7200:
            status = "stale_snapshot"
        else:
            status = "snapshot_available"
        data = {
            "status": status,
            "source": "GitHub Actions published snapshot",
            "scan_status": snapshot.get("scan_status"),
            "generated_at_utc": generated,
            "age_seconds": age_seconds,
            "source_commit": snapshot.get("source_commit"),
            "signal_count": snapshot.get("signal_count"),
            "execution_allowed": False,
            "refresh_note": "Snapshot cadence follows the engine publisher workflow; this is not a live API. Snapshots older than two hours are marked stale.",
        }
        if snapshot.get("error_type"):
            data["error_type"] = snapshot["error_type"]
        return EngineResponse("snapshot-v1", data, snapshot["generated_at_utc"], snapshot.get("source_commit") or None)

    async def signals(self, **filters) -> EngineResponse:
        snapshot = await self._load()
        rows = snapshot["signals"]
        symbol = filters.get("symbol")
        timeframe = filters.get("timeframe")
        status = filters.get("status")
        if symbol:
            rows = [r for r in rows if str(r.get("symbol", "")).casefold() == str(symbol).casefold()]
        if timeframe:
            rows = [r for r in rows if str(r.get("timeframe", "")).casefold() == str(timeframe).casefold()]
        if status:
            rows = [r for r in rows if str(r.get("status", "")).casefold() == str(status).casefold()]
        limit = filters.get("limit", 50)
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 50:
            raise EngineResponseError("Snapshot signal limit must be between 1 and 50")
        rows = rows[:limit]
        return EngineResponse("snapshot-v1", rows, snapshot["generated_at_utc"], snapshot.get("source_commit") or None)

    async def signal(self, signal_id: str) -> EngineResponse:
        response = await self.signals(limit=50)
        for row in response.data:
            if str(row.get("signal_id") or row.get("report_id") or "") == str(signal_id):
                return EngineResponse(response.api_version, row, response.data_timestamp, response.request_id)
        raise EngineResponseError("Signal ID was not found in the latest published snapshot")

    async def _not_in_snapshot(self, *_args, **_kwargs):
        raise EngineResponseError(
            "این منبع انتشار فقط وضعیت و فهرست سیگنال‌های منتشرشده را دارد؛ "
            "برای تحلیل، DNA، گزارش و R&D باید API عملیاتی موتور پیاده‌سازی شود."
        )

    analyses = _not_in_snapshot
    signal_events = _not_in_snapshot
    asset_dna = _not_in_snapshot
    asset_dna_versions = _not_in_snapshot
    research = _not_in_snapshot
    scores = _not_in_snapshot
    performance_report = _not_in_snapshot
