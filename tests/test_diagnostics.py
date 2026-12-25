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
            "ENGINE_API_BASE_URL": "https://engine.private",
        }
        with patch.dict(os.environ, env, clear=True):
            result = bot_status("bale")
        self.assertIn("دستیار متنی: متغیرها تنظیم شده", result)
        self.assertIn("اتصال واقعی هنوز باید تأیید شود", result)
        self.assertNotIn(secret, result)
        self.assertNotIn("private.example", result)

    def test_status_does_not_report_audio_features(self):
        with patch.dict(os.environ, {"STT_API_KEY": "key"}, clear=True):
            result = bot_status("telegram")
        self.assertNotIn("گفتار به متن", result)
        self.assertNotIn("STT_", result)
        self.assertIn("توکن پلتفرم: تنظیم نشده", result)


if __name__ == "__main__":
    unittest.main()
