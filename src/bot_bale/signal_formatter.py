"""Persian, source-faithful formatting for engine-published signals."""
from __future__ import annotations

from typing import Any


MARKET_LABELS = {
    "crypto": "ارز دیجیتال",
    "forex": "فارکس",
    "metals": "فلزات",
    "metal": "فلزات",
    "energy": "انرژی",
    "indices": "شاخص‌ها",
    "index": "شاخص‌ها",
}


def _first(*values: Any, default: Any = "نامشخص") -> Any:
    for value in values:
        if value is not None and value != "":
            return value
    return default


def _price(signal: dict, key: str, *aliases: str) -> Any:
    risk = signal.get("risk") if isinstance(signal.get("risk"), dict) else {}
    analysis = signal.get("analysis_report")
    analysis_risk = analysis.get("risk") if isinstance(analysis, dict) and isinstance(analysis.get("risk"), dict) else {}
    metadata = signal.get("metadata") if isinstance(signal.get("metadata"), dict) else {}
    return _first(
        signal.get(key),
        *(signal.get(alias) for alias in aliases),
        risk.get(key), *(risk.get(alias) for alias in aliases),
        analysis_risk.get(key), *(analysis_risk.get(alias) for alias in aliases),
        metadata.get(key), *(metadata.get(alias) for alias in aliases),
    )


def _evidence_line(item: Any) -> str:
    if not isinstance(item, dict):
        return ""
    label = str(item.get("label") or item.get("category") or "").strip()
    reason = str(item.get("reason") or item.get("description") or "").strip()
    if label and reason:
        return f"{label}: {reason}"
    return label or reason


def format_signal(signal: dict, *, generated_at: str | None = None) -> str:
    if not isinstance(signal, dict):
        return "رکورد سیگنال ساختار معتبری ندارد؛ از نمایش آن خودداری شد."

    symbol = _first(signal.get("symbol"))
    market_raw = _first(
        signal.get("market"),
        signal.get("market_type"),
        signal.get("market_classification"),
        signal.get("asset_class"),
        default="",
    )
    market_key = str(market_raw).strip().lower()
    market = MARKET_LABELS.get(market_key, str(market_raw) if market_raw else "نامشخص")
    direction = str(_first(signal.get("signal"), signal.get("direction"), default="نامشخص")).upper()
    direction_label = {"BUY": "خرید (BUY)", "SELL": "فروش (SELL)"}.get(direction, direction)
    timeframe = _first(signal.get("timeframe"))
    created = _first(signal.get("created_at"), signal.get("published_at"))
    signal_id = _first(signal.get("signal_id"), signal.get("report_id"))
    entry = _price(signal, "entry", "entry_price")
    stop = _price(signal, "stop_loss", "sl")
    tp1 = _price(signal, "tp1")
    tp2 = _price(signal, "tp2")
    tp3 = _price(signal, "tp3")

    targets = signal.get("targets")
    if isinstance(targets, (list, tuple)):
        tp1 = _first(tp1, targets[0] if len(targets) > 0 else None)
        tp2 = _first(tp2, targets[1] if len(targets) > 1 else None)
        tp3 = _first(tp3, targets[2] if len(targets) > 2 else None)

    risk = signal.get("risk") if isinstance(signal.get("risk"), dict) else {}
    analysis = signal.get("analysis_report") if isinstance(signal.get("analysis_report"), dict) else {}
    analysis_risk = analysis.get("risk") if isinstance(analysis.get("risk"), dict) else {}
    rr = _first(signal.get("risk_reward"), risk.get("rr"), risk.get("rr1"), analysis_risk.get("rr"))

    lines = [
        f"📊 سیگنال موتور | {symbol}",
        f"نوع بازار: {market}",
        f"تایم‌فریم: {timeframe}",
        f"جهت: {direction_label}",
        f"شناسه: {signal_id}",
        f"زمان انتشار ثبت‌شده: {created}",
        "",
        f"ورود (Entry): {entry}",
        f"حد ضرر (SL): {stop}",
        f"هدف اول (TP1): {tp1}",
        f"هدف دوم (TP2): {tp2}",
        f"هدف سوم (TP3): {tp3}",
    ]
    if rr != "نامشخص":
        lines.append(f"نسبت ریسک به بازده ثبت‌شده: {rr}")

    supporting = analysis.get("supporting_evidence")
    opposing = analysis.get("opposing_evidence")
    supporting = supporting if isinstance(supporting, list) else []
    opposing = opposing if isinstance(opposing, list) else []
    reasons = [line for item in supporting if (line := _evidence_line(item))][:3]
    warnings = [line for item in opposing if (line := _evidence_line(item))][:1]

    lines.extend(["", "چرا این سیگنال صادر شده؟"])
    if reasons:
        lines.extend(f"• {line}" for line in reasons)
    else:
        summary = str(signal.get("analysis_text") or "").strip()
        if summary:
            lines.append(summary[:600] + ("…" if len(summary) > 600 else ""))
        else:
            lines.append("خلاصه شواهد در داده منتشرشده موجود نیست؛ دلیل صدور را حدس نمی‌زنم.")
    if warnings:
        lines.append(f"ملاحظه مخالف ثبت‌شده: {warnings[0]}")

    score = _first(signal.get("final_score"), signal.get("score"), default=None)
    if score is not None:
        lines.append(f"امتیاز کیفیت تحلیل: {score}/100 (این عدد احتمال برد نیست.)")
    confluence = signal.get("confluence")
    if confluence is not None:
        lines.append(f"همگرایی شواهد: {confluence}%")

    status = _first(signal.get("status"), signal.get("publication_status"), default="منتشرشده")
    lines.extend(["", f"وضعیت ثبت‌شده: {status}"])
    if signal.get("execution_allowed") is False:
        lines.append("وضعیت اجرا: فقط پژوهشی؛ هیچ سفارشی اجرا نمی‌شود.")
    if generated_at:
        lines.append(f"زمان تولید فایل منبع: {generated_at}")
    if signal.get("market_timestamp"):
        lines.append(f"زمان کندل مبنای تحلیل: {signal['market_timestamp']}")
    return "\n".join(lines)


def format_signal_list(signals: Any, *, generated_at: str | None = None) -> str:
    if not isinstance(signals, list):
        return "پاسخ موتور برای فهرست سیگنال‌ها ساختار معتبر ندارد."
    if not signals:
        lines = ["در آخرین فایل انتشار موتور، سیگنالی ثبت نشده است."]
        if generated_at:
            lines.append(f"زمان تولید فایل: {generated_at}")
        lines.append("این موضوع به‌تنهایی به معنی نبود فرصت یا سالم‌بودن کامل موتور نیست.")
        return "\n".join(lines)
    blocks = [format_signal(item, generated_at=generated_at) for item in signals]
    return f"تعداد سیگنال‌های موجود در آخرین انتشار: {len(signals)}\n\n" + "\n\n──────────────\n\n".join(blocks)
