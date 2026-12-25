"""Display engine-calculated performance report fields without recalculation."""
from __future__ import annotations

import json
from typing import Any

LABELS = {
    "period": "بازه", "generated_at": "زمان تولید گزارش", "sample_size": "حجم نمونه",
    "total": "کل سیگنال‌ها", "win": "برد", "loss": "باخت", "breakeven": "سر‌به‌سر",
    "open": "باز", "invalid": "نامعتبر", "win_rate": "درصد برد", "loss_rate": "درصد باخت",
    "breakeven_rate": "درصد سر‌به‌سر", "gross_pnl": "سود/زیان ناخالص", "net_pnl": "سود/زیان خالص",
    "fees": "کارمزد", "slippage": "لغزش", "compounded_return": "بازده مرکب",
    "max_drawdown": "حداکثر افت سرمایه", "data_completeness": "کامل‌بودن داده", "methodology": "روش محاسبه",
}


def _display(value: Any) -> str:
    if value is None:
        return "در داده موتور موجود نیست"
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)
    return str(value)


def _sparkline(values: Any) -> str | None:
    if not isinstance(values, list) or not values:
        return None
    numeric = [float(value) for value in values if isinstance(value, (int, float)) and not isinstance(value, bool)]
    if len(numeric) != len(values):
        return None
    low, high = min(numeric), max(numeric)
    bars = "▁▂▃▄▅▆▇█"
    if high == low:
        return bars[3] * len(numeric)
    return "".join(bars[round((value - low) / (high - low) * (len(bars) - 1))] for value in numeric)


def format_performance_report(data: Any) -> str:
    """Format engine fields as-is; do not calculate or infer missing metrics."""
    if not isinstance(data, dict):
        return json.dumps(data, ensure_ascii=False, indent=2, default=str)
    lines = ["گزارش عملکرد (مقادیر عیناً از موتور دریافت شده‌اند)"]
    for key in ("period", "generated_at", "sample_size"):
        if key in data:
            lines.append(f"{LABELS[key]}: {_display(data[key])}")
    counts = data.get("counts")
    if isinstance(counts, dict):
        lines.append("وضعیت سیگنال‌ها:")
        for key in ("total", "win", "loss", "breakeven", "open", "invalid"):
            if key in counts:
                lines.append(f"  {LABELS[key]}: {_display(counts[key])}")
    rates = data.get("rates")
    if isinstance(rates, dict):
        lines.append("نرخ‌ها:")
        for key in ("win_rate", "loss_rate", "breakeven_rate"):
            if key in rates:
                lines.append(f"  {LABELS[key]}: {_display(rates[key])}")
    pnl = data.get("pnl")
    if isinstance(pnl, dict):
        lines.append("سود و زیان:")
        for key in ("gross_pnl", "net_pnl", "fees", "slippage", "compounded_return", "max_drawdown"):
            if key in pnl:
                lines.append(f"  {LABELS[key]}: {_display(pnl[key])}")
    for key in ("data_completeness", "methodology"):
        if key in data:
            lines.append(f"{LABELS[key]}: {_display(data[key])}")
    curve = _sparkline(data.get("equity_curve"))
    if curve is not None:
        lines.append(f"نمودار فشرده ارزش حساب (بر اساس داده موتور): {curve}")
    breakdown = data.get("breakdown")
    if isinstance(breakdown, list):
        lines.append("تفکیک گزارش:")
        for item in breakdown[:20]:
            if isinstance(item, dict):
                label = item.get("label", item.get("name", "بدون عنوان"))
                details = "، ".join(
                    f"{k}={_display(v)}" for k, v in item.items()
                    if k not in {"label", "name"}
                )
                if not details:
                    details = "جزئیات ثبت نشده"
                lines.append(f"  {label}: {details}")
            else:
                lines.append(f"  {_display(item)}")
    if len(lines) == 1:
        lines.append("ساختار داده گزارش هنوز با قالب نمایشی ربات تطبیق داده نشده است.")
        lines.append(json.dumps(data, ensure_ascii=False, indent=2, default=str))
    return "\n".join(lines)
