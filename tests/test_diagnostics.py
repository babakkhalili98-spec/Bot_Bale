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


    def test_default_history_limit_matches_sqlite_default(self):
        with patch.dict(os.environ, {}, clear=True):
            result = bot_status("bale")
        self.assertIn("سقف تاریخچه هر کاربر: 30 نوبت", result)

    def test_invalid_history_limit_is_reported(self):
        with patch.dict(os.environ, {"BOT_HISTORY_MAX_TURNS": "0"}, clear=True):
            result = bot_status("bale")
        self.assertIn("سقف تاریخچه هر کاربر: تنظیم نامعتبر نوبت", result)


if __name__ == "__main__":
    unittest.main()
