import unittest

from bot_bale.signal_formatter import format_signal, format_signal_list


class SignalFormatterTests(unittest.TestCase):
    def sample(self):
        return {
            "signal_id": "SIG-20261226-ABC",
            "symbol": "BTCUSDT",
            "market": "crypto",
            "timeframe": "4h",
            "signal": "BUY",
            "entry": 87000,
            "stop_loss": 85000,
            "tp1": 90000,
            "tp2": 93000,
            "tp3": 96000,
            "created_at": "2026-12-26T10:00:00Z",
            "final_score": 82,
            "confluence": 76,
            "execution_allowed": False,
            "publication_status": "RESEARCH_ONLY",
            "analysis_report": {
                "supporting_evidence": [
                    {"label": "ساختار بازار", "reason": "شکست سقف تأییدشده"},
                    {"label": "RSI", "reason": "مومنتوم همسو"},
                ],
                "opposing_evidence": [
                    {"label": "حجم", "reason": "تأیید حجم محدود است"},
                ],
                "risk": {"rr": 1.5},
            },
        }

    def test_formats_required_signal_fields_and_reason(self):
        rendered = format_signal(self.sample(), generated_at="2026-12-26T10:17:00Z")
        for expected in (
            "BTCUSDT", "ارز دیجیتال", "4h", "خرید (BUY)", "Entry): 87000",
            "حد ضرر (SL): 85000", "TP1): 90000", "TP2): 93000",
            "TP3): 96000", "ساختار بازار", "RSI", "حجم",
            "امتیاز کیفیت تحلیل: 82/100", "این عدد احتمال برد نیست",
            "فقط پژوهشی", "2026-12-26T10:17:00Z",
        ):
            self.assertIn(expected, rendered)

    def test_does_not_invent_missing_evidence(self):
        signal = self.sample()
        signal["analysis_report"]["supporting_evidence"] = []
        signal.pop("analysis_text", None)
        rendered = format_signal(signal)
        self.assertIn("دلیل صدور را حدس نمی‌زنم", rendered)

    def test_empty_snapshot_is_not_described_as_no_market_opportunity(self):
        rendered = format_signal_list([], generated_at="2026-12-26T10:17:00Z")
        self.assertIn("سیگنالی ثبت نشده", rendered)
        self.assertIn("به معنی نبود فرصت", rendered)

    def test_formats_list(self):
        rendered = format_signal_list([self.sample()])
        self.assertIn("تعداد سیگنال", rendered)
        self.assertIn("BTCUSDT", rendered)


if __name__ == "__main__":
    unittest.main()
