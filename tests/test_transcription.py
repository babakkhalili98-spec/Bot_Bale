import unittest

import httpx

from bot_bale.models import IncomingMessage, MessageKind
from bot_bale.transcription import (
    OpenAICompatibleTranscriber,
    TranscriptionConfigurationError,
    TranscriptionError,
    VoiceFile,
)


def voice_message():
    return IncomingMessage(
        platform="bale", user_id="u1", chat_id="c1", message_id="m1",
        kind=MessageKind.VOICE, media_file_id="voice-id",
    )


class TranscriptionTests(unittest.IsolatedAsyncioTestCase):
    async def test_transcribes_downloaded_audio_and_sends_farsi_language(self):
        requests = []

        async def handler(request):
            requests.append(request)
            self.assertEqual(request.url.path, "/v1/audio/transcriptions")
            self.assertIn("Bearer stt-secret", request.headers["Authorization"])
            body = request.content.decode("latin1")
            self.assertIn('name="model"', body)
            self.assertIn("test-model", body)
            self.assertIn('name="language"', body)
            self.assertIn("fa", body)
            self.assertIn("sample audio", body)
            return httpx.Response(200, json={"text": "وضعیت بازار را بررسی کن"})

        async def downloader(file_id):
            self.assertEqual(file_id, "voice-id")
            return VoiceFile(b"sample audio", "voice.ogg", "audio/ogg")

        transcriber = OpenAICompatibleTranscriber(
            base_url="https://stt.example/v1",
            api_key="stt-secret",
            model="test-model",
            downloader=downloader,
            transport=httpx.MockTransport(handler),
        )
        self.assertEqual(await transcriber(voice_message()), "وضعیت بازار را بررسی کن")
        self.assertEqual(len(requests), 1)

    async def test_empty_audio_is_rejected(self):
        async def downloader(file_id):
            return VoiceFile(b"", "voice.ogg", "audio/ogg")

        transcriber = OpenAICompatibleTranscriber(
            base_url="https://stt.example/v1", api_key="key", model="model",
            downloader=downloader,
        )
        with self.assertRaisesRegex(TranscriptionError, "خالی"):
            await transcriber(voice_message())

    async def test_oversized_audio_is_rejected_before_provider_request(self):
        async def downloader(file_id):
            return VoiceFile(b"x" * 2048, "voice.ogg", "audio/ogg")

        transcriber = OpenAICompatibleTranscriber(
            base_url="https://stt.example/v1", api_key="key", model="model",
            downloader=downloader, max_audio_bytes=1024,
        )
        with self.assertRaisesRegex(TranscriptionError, "حد مجاز"):
            await transcriber(voice_message())

    async def test_provider_failure_becomes_safe_transcription_error(self):
        async def handler(request):
            return httpx.Response(429, json={"error": "rate limited"})

        async def downloader(file_id):
            return VoiceFile(b"audio", "voice.ogg", "audio/ogg")

        transcriber = OpenAICompatibleTranscriber(
            base_url="https://stt.example/v1", api_key="key", model="model",
            downloader=downloader, transport=httpx.MockTransport(handler),
        )
        with self.assertRaisesRegex(TranscriptionError, "HTTP 429"):
            await transcriber(voice_message())

    async def test_partial_environment_configuration_is_rejected(self):
        from unittest.mock import patch
        with patch.dict("os.environ", {"STT_API_KEY": "key"}, clear=True):
            with self.assertRaises(TranscriptionConfigurationError):
                OpenAICompatibleTranscriber.from_env(lambda file_id: None)


if __name__ == "__main__":
    unittest.main()
