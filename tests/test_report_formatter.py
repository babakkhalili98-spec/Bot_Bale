import unittest

from bot_bale.report_formatter import format_performance_report


class PerformanceReportFormatterTests(unittest.TestCase):
    def test_formats_engine_metrics_without_recalculating(self):
        report = {
            "period": "3m",
            "generated_at": "2026-12-25T00:00:00Z",
            "sample_size": 120,
            "counts": {"total": 120, "win": 60, "loss": 30, "breakeven": 10, "open": 15, "invalid": 5},
            "rates": {"win_rate": "50%", "loss_rate": "25%", "breakeven_rate": "8.33%"},
            "pnl": {
                "gross_pnl": "125.4 USDT", "net_pnl": "110.2 USDT",
                "fees": "10 USDT", "slippage": "5.2 USDT",
                "compounded_return": "12.5%", "max_drawdown": "4.1%",
            },
            "breakdown": [{"label": "BTCUSDT", "total": 20, "net_pnl": "30 USDT"}],\n            "equity_curve": [10000, 10100, 9900, 10500],
        }
        output = format_performance_report(report)
        for expected in ("کل سیگنال‌ها: 120", "برد: 60", "سود/زیان خالص: 110.2 USDT",
                         "بازده مرکب: 12.5%", "BTCUSDT", "net_pnl=30 USDT", "نمودار فشرده ارزش حساب", "▁"):
            self.assertIn(expected, output)

    def test_missing_fields_are_not_fabricated(self):
        output = format_performance_report({"period": "week", "counts": {"total": 4}})
        self.assertIn("کل سیگنال‌ها: 4", output)
        self.assertNotIn("برد:", output)
        self.assertNotIn("درصد برد:", output)

    def test_unknown_shape_is_preserved_as_json(self):
        output = format_performance_report({"unexpected": "value"})
        self.assertIn('"unexpected": "value"', output)


if __name__ == "__main__":
    unittest.main()
