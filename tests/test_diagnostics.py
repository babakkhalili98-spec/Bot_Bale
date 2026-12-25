import os
import unittest
from unittest.mock import patch

from bot_bale.diagnostics import bot_status


class DiagnosticsTests(unittest.TestCase):
    def test_status_shows_readiness_without_exposing_secrets(self):
        secret = "very-secret-token"
        env = {
            "BALE_BOT_TOKEN": secret,
            "ASSISTANT_API_BASE_URL": "https://private.example",
            "ASSISTANT_API_KEY": secret,
            "ASSISTANT_MODEL": "model",
            "STT_API_BASE_URL": "https://stt.example",
            "STT_API_KEY": secret,
            "STT_MODEL": "stt-model",
            "ENGINE_API_BASE_URL": "https://engine.private",
        }
        with patch.dict(os.environ, env, clear=True):
            result = bot_status("bale")
        self.assertIn("دستیار متنی: متغیرها تنظیم شده", result)
        self.assertIn("تبدیل گفتار به متن: متغیرها تنظیم شده", result)
        self.assertIn("اتصال واقعی هنوز باید تأیید شود", result)
        self.assertNotIn(secret, result)
        self.assertNotIn("private.example", result)

    def test_partial_provider_configuration_is_not_reported_as_ready(self):
        with patch.dict(os.environ, {"STT_API_KEY": "key"}, clear=True):
            result = bot_status("telegram")
        self.assertIn("تبدیل گفتار به متن: غیرفعال", result)
        self.assertIn("توکن پلتفرم: تنظیم نشده", result)


if __name__ == "__main__":
    unittest.main()
