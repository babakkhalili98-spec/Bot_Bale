import os
import unittest
from unittest.mock import patch

import httpx

from bot_bale.engine_client import (
    EngineClient,
    EngineConfigurationError,
    EngineResponseError,
    EngineTransportError,
)


def response(payload, status=200):
    return httpx.Response(status, json=payload)


class EngineClientTests(unittest.IsolatedAsyncioTestCase):
    async def test_successful_envelope_and_metadata(self):
        async def handler(request):
            self.assertEqual(request.method, "GET")
            self.assertEqual(request.url.path, "/api/v1/health")
            return response({
                "api_version": "v1",
                "data_timestamp": "2026-12-25T00:00:00Z",
                "request_id": "req-1",
                "data": {"status": "ok"},
            })

        client = EngineClient("https://engine.example", transport=httpx.MockTransport(handler))
        result = await client.health()
        self.assertEqual(result.data, {"status": "ok"})
        self.assertEqual(result.api_version, "v1")
        self.assertEqual(result.request_id, "req-1")

    async def test_bearer_token_and_query_parameters(self):
        async def handler(request):
            self.assertEqual(request.headers["Authorization"], "Bearer secret-token")
            self.assertEqual(request.url.params["symbol"], "BTCUSDT")
            self.assertEqual(request.url.params["limit"], "5")
            return response({"api_version": "v1", "data": []})

        client = EngineClient(
            "https://engine.example/", "secret-token",
            transport=httpx.MockTransport(handler),
        )
        await client.signals(symbol="BTCUSDT", limit=5)

    async def test_signal_identifier_is_url_encoded(self):
        async def handler(request):
            self.assertIn("signal%2Fwith%20space", str(request.url))
            return response({"api_version": "v1", "data": {"id": "ok"}})

        client = EngineClient("https://engine.example", transport=httpx.MockTransport(handler))
        await client.signal("signal/with space")

    async def test_missing_base_url_rejected(self):
        with self.assertRaises(EngineConfigurationError):
            EngineClient("")

    async def test_invalid_base_urls_rejected(self):
        for url in ("ftp://engine.example", "https://user:pass@engine.example", "https://engine.example/path?q=1"):
            with self.subTest(url=url), self.assertRaises(EngineConfigurationError):
                EngineClient(url)

    async def test_invalid_timeout_rejected(self):
        with self.assertRaises(EngineConfigurationError):
            EngineClient("https://engine.example", timeout=0)

    async def test_missing_env_configuration_rejected(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(EngineConfigurationError):
                EngineClient.from_env()

    async def test_http_error_is_sanitized(self):
        async def handler(request):
            return response({"detail": "private server detail"}, status=503)

        client = EngineClient("https://engine.example", transport=httpx.MockTransport(handler))
        with self.assertRaisesRegex(EngineTransportError, "HTTP 503") as caught:
            await client.health()
        self.assertNotIn("private server detail", str(caught.exception))

    async def test_network_error_is_reported(self):
        async def handler(request):
            raise httpx.ConnectError("internal connection detail", request=request)

        client = EngineClient("https://engine.example", transport=httpx.MockTransport(handler))
        with self.assertRaisesRegex(EngineTransportError, "Could not reach"):
            await client.health()

    async def test_timeout_is_reported(self):
        async def handler(request):
            raise httpx.ReadTimeout("internal timeout detail", request=request)

        client = EngineClient("https://engine.example", transport=httpx.MockTransport(handler))
        with self.assertRaisesRegex(EngineTransportError, "timed out"):
            await client.health()

    async def test_oversized_engine_response_is_rejected(self):
        async def handler(request):
            return httpx.Response(200, content=b"x" * 2048)

        client = EngineClient(
            "https://engine.example",
            transport=httpx.MockTransport(handler),
            max_response_bytes=1024,
        )
        with self.assertRaisesRegex(EngineResponseError, "size limit"):
            await client.health()

    async def test_invalid_content_length_is_rejected(self):
        async def handler(request):
            return httpx.Response(200, headers={"content-length": "invalid"}, content=b"{}")

        client = EngineClient("https://engine.example", transport=httpx.MockTransport(handler))
        with self.assertRaisesRegex(EngineResponseError, "invalid Content-Length"):
            await client.health()

    async def test_invalid_response_size_limit_rejected(self):
        with self.assertRaises(EngineConfigurationError):
            EngineClient("https://engine.example", max_response_bytes=100)

    async def test_malformed_json_rejected(self):
        async def handler(request):
            return httpx.Response(200, content=b"not-json")

        client = EngineClient("https://engine.example", transport=httpx.MockTransport(handler))
        with self.assertRaisesRegex(EngineResponseError, "valid JSON"):
            await client.health()

    async def test_non_object_json_rejected(self):
        async def handler(request):
            return response(["not", "an", "object"])

        client = EngineClient("https://engine.example", transport=httpx.MockTransport(handler))
        with self.assertRaisesRegex(EngineResponseError, "JSON object"):
            await client.health()

    async def test_unsupported_or_missing_api_version_rejected(self):
        for payload in ({"api_version": "v2", "data": {}}, {"data": {}}):
            async def handler(request, body=payload):
                return response(body)

            client = EngineClient("https://engine.example", transport=httpx.MockTransport(handler))
            with self.subTest(payload=payload), self.assertRaises(EngineResponseError):
                await client.health()

    async def test_missing_data_rejected(self):
        async def handler(request):
            return response({"api_version": "v1"})

        client = EngineClient("https://engine.example", transport=httpx.MockTransport(handler))
        with self.assertRaisesRegex(EngineResponseError, "missing data"):
            await client.health()

    async def test_invalid_metadata_types_rejected(self):
        for payload in (
            {"api_version": "v1", "data": {}, "request_id": 123},
        ):
            async def handler(request, body=payload):
                return response(body)

            client = EngineClient("https://engine.example", transport=httpx.MockTransport(handler))
            with self.subTest(payload=payload), self.assertRaises(EngineResponseError):
                await client.health()

    async def test_resource_path_traversal_rejected(self):
        client = EngineClient("https://engine.example")
        for path in ("../admin", "/signals/../admin", "//other-host/path", "/health?x=1", "/health#frag"):
            with self.subTest(path=path), self.assertRaises(EngineConfigurationError):
                await client.get(path)

    async def test_requests_are_get_only(self):
        methods = []

        async def handler(request):
            methods.append(request.method)
            return response({"api_version": "v1", "data": {}})

        client = EngineClient("https://engine.example", transport=httpx.MockTransport(handler))
        await client.health()
        await client.signals(limit=1)
        await client.signal("abc")
        self.assertEqual(methods, ["GET", "GET", "GET"])


    async def test_engine_timestamp_epoch_seconds_is_normalized_to_utc_iso(self):
        async def handler(request):
            return response({
                "api_version": "v1",
                "data_timestamp": 1_798_761_600,
                "data": {},
            })

        client = EngineClient("https://engine.example", transport=httpx.MockTransport(handler))
        result = await client.health()
        self.assertEqual(result.data_timestamp, "2027-01-01T00:00:00.000Z")

    async def test_engine_timestamp_epoch_milliseconds_is_normalized_to_same_utc_iso(self):
        async def handler(request):
            return response({
                "api_version": "v1",
                "data_timestamp": 1_798_761_600_000,
                "data": {},
            })

        client = EngineClient("https://engine.example", transport=httpx.MockTransport(handler))
        result = await client.health()
        self.assertEqual(result.data_timestamp, "2027-01-01T00:00:00.000Z")

    async def test_invalid_engine_timestamp_is_rejected(self):
        async def handler(request):
            return response({
                "api_version": "v1",
                "data_timestamp": "not-a-timestamp",
                "data": {},
            })

        client = EngineClient("https://engine.example", transport=httpx.MockTransport(handler))
        with self.assertRaisesRegex(EngineResponseError, "Unix epoch"):
            await client.health()


if __name__ == "__main__":
    unittest.main()
