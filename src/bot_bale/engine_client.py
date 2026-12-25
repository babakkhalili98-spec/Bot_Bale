"""Read-only HTTP client for the proposed AI_Signal_Engine v1 contract.

The routes are provisional until AI_Signal_Engine publishes the matching API.
This client deliberately exposes GET operations only.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping
from urllib.parse import quote, urlsplit

import httpx
import json

from .time_utils import timestamp_to_iso8601


class EngineClientError(Exception):
    """Base error for engine communication and contract failures."""


class EngineConfigurationError(EngineClientError):
    """Invalid or missing local engine configuration."""


class EngineTransportError(EngineClientError):
    """Network, timeout, or HTTP status failure."""


class EngineResponseError(EngineClientError):
    """Malformed or incompatible engine response."""


@dataclass(frozen=True, slots=True)
class EngineResponse:
    api_version: str
    data: Any
    data_timestamp: str | None = None
    request_id: str | None = None


class EngineClient:
    """Small async client. It never writes to the engine."""

    API_PREFIX = "/api/v1"

    def __init__(
        self,
        base_url: str,
        token: str | None = None,
        timeout: float = 10.0,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        max_response_bytes: int = 2 * 1024 * 1024,
    ) -> None:
        if not isinstance(base_url, str) or not base_url.strip():
            raise EngineConfigurationError("ENGINE_API_BASE_URL is required")
        parsed = urlsplit(base_url.strip())
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.netloc
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
        ):
            raise EngineConfigurationError("Engine base URL must be an http(s) URL without credentials, query, or fragment")
        if timeout <= 0:
            raise EngineConfigurationError("timeout must be greater than zero")
        if not isinstance(max_response_bytes, int) or max_response_bytes < 1024:
            raise EngineConfigurationError("max_response_bytes must be an integer of at least 1024")

        self._base_url = base_url.strip().rstrip("/")
        self._token = token.strip() if token and token.strip() else None
        self._timeout = timeout
        self._transport = transport
        self._max_response_bytes = max_response_bytes

    @classmethod
    def from_env(cls, *, timeout: float = 10.0, transport: httpx.AsyncBaseTransport | None = None) -> "EngineClient":
        import os

        return cls(
            os.getenv("ENGINE_API_BASE_URL", ""),
            os.getenv("ENGINE_API_TOKEN"),
            timeout,
            transport=transport,
        )

    async def close(self) -> None:
        """No-op: each request owns and closes its short-lived HTTP client."""

    async def get(self, resource: str, params: Mapping[str, Any] | None = None) -> EngineResponse:
        """GET one resource under /api/v1; arbitrary methods are not exposed."""
        if not isinstance(resource, str) or not resource.startswith("/") or resource.startswith("//"):
            raise EngineConfigurationError("resource must be an absolute path within the API")
        if "?" in resource or "#" in resource or "\\" in resource:
            raise EngineConfigurationError("resource must not contain query, fragment, or backslash")
        segments = resource.split("/")
        if any(segment in {".", ".."} for segment in segments):
            raise EngineConfigurationError("resource path traversal is not allowed")

        url = f"{self._base_url}{self.API_PREFIX}{resource}"
        headers = {"Accept": "application/json"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"

        try:
            async with httpx.AsyncClient(
                timeout=self._timeout,
                transport=self._transport,
                follow_redirects=False,
            ) as client:
                chunks: list[bytes] = []
                total = 0
                async with client.stream("GET", url, params=params, headers=headers) as response:
                    response.raise_for_status()
                    content_length = response.headers.get("content-length")
                    if content_length:
                        try:
                            announced_size = int(content_length)
                        except ValueError as exc:
                            raise EngineResponseError("Engine response has invalid Content-Length") from exc
                        if announced_size > self._max_response_bytes:
                            raise EngineResponseError("Engine response exceeds configured size limit")
                    async for chunk in response.aiter_bytes():
                        total += len(chunk)
                        if total > self._max_response_bytes:
                            raise EngineResponseError("Engine response exceeds configured size limit")
                        chunks.append(chunk)
                raw_body = b"".join(chunks)
        except httpx.TimeoutException as exc:
            raise EngineTransportError("Engine request timed out") from exc
        except httpx.HTTPStatusError as exc:
            raise EngineTransportError(f"Engine returned HTTP {exc.response.status_code}") from exc
        except httpx.RequestError as exc:
            raise EngineTransportError("Could not reach the engine") from exc

        try:
            payload = json.loads(raw_body)
        except (ValueError, UnicodeDecodeError) as exc:
            raise EngineResponseError("Engine response is not valid JSON") from exc

        if not isinstance(payload, dict):
            raise EngineResponseError("Engine response must be a JSON object")
        version = payload.get("api_version")
        if version != "v1":
            raise EngineResponseError(f"Unsupported or missing API version: {version!r}")
        if "data" not in payload:
            error = payload.get("error")
            if isinstance(error, dict):
                code = error.get("code", "UNKNOWN")
                raise EngineResponseError(f"Engine API error: {code}")
            raise EngineResponseError("Engine response is missing data")
        timestamp = payload.get("data_timestamp")
        request_id = payload.get("request_id")
        if timestamp is not None:
            try:
                timestamp = timestamp_to_iso8601(timestamp)
            except ValueError as exc:
                raise EngineResponseError(
                    "data_timestamp must be Unix epoch seconds/milliseconds or ISO-8601"
                ) from exc
        if request_id is not None and not isinstance(request_id, str):
            raise EngineResponseError("request_id must be a string")
        return EngineResponse(version, payload["data"], timestamp, request_id)

    async def health(self) -> EngineResponse:
        return await self.get("/health")

    async def analyses(self, **filters: Any) -> EngineResponse:
        return await self.get("/analyses", params=filters)

    async def signals(self, **filters: Any) -> EngineResponse:
        return await self.get("/signals", params=filters)

    async def signal(self, signal_id: str) -> EngineResponse:
        return await self.get(f"/signals/{quote(str(signal_id), safe='')}")

    async def signal_events(self, signal_id: str) -> EngineResponse:
        return await self.get(f"/signals/{quote(str(signal_id), safe='')}/events")

    async def asset_dna(self, symbol: str) -> EngineResponse:
        return await self.get(f"/assets/{quote(str(symbol), safe='')}/dna")

    async def asset_dna_versions(self, symbol: str) -> EngineResponse:
        return await self.get(f"/assets/{quote(str(symbol), safe='')}/dna/versions")

    async def research(self, **filters: Any) -> EngineResponse:
        return await self.get("/research", params=filters)

    async def scores(self, **filters: Any) -> EngineResponse:
        return await self.get("/scores", params=filters)

    async def performance_report(self, **filters: Any) -> EngineResponse:
        return await self.get("/reports/performance", params=filters)
