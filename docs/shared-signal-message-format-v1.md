# Shared signal message format v1

The ChatGPT read-only view and both Bot_Bale platform adapters use the same presentation contract.

## Required order

1. Symbol and market type (crypto, forex, metals, energy, or indices).
2. Timeframe and direction (BUY / SELL).
3. Permanent signal ID and engine publication timestamp.
4. Creation timestamp from the engine.
5. Entry, stop loss, TP1, TP2, TP3.
6. Short reason for issuance, derived only from the engine's supporting evidence.
7. At most one relevant opposing-evidence warning.
8. Analysis quality score, explicitly labelled as a score and not a win probability.
9. Current source status and signal-only / no-execution notice.
10. Source age or freshness warning.

## Source and rendering rules

- The engine is authoritative for all values, reasons, classifications, and status.
- The presentation layer may translate labels and shorten explanatory text; it must not calculate or infer trading values.
- Missing fields are displayed as unavailable.
- When structured supporting evidence exists, show up to three supporting items and at most one opposing item.
- If supporting evidence is absent, use a short excerpt of the engine's `analysis_text`; if that is also absent, state that the rationale is unavailable.
- The 0–100 analysis score is not a probability of profit or win rate.
- A zero-signal snapshot means no signal was present in that publication file, not that no market opportunity exists.
- Do not display a stale snapshot as current.
- No orders, paper trades, signal edits, or DNA changes are permitted through this presentation format.

## Example layout

```text
📊 سیگنال موتور | BTCUSDT
نوع بازار: ارز دیجیتال
تایم‌فریم: 4h
جهت: خرید (BUY)
شناسه: SIG-...
زمان انتشار ثبت‌شده: 2026-12-26T10:00:00Z

ورود (Entry): ...
حد ضرر (SL): ...
هدف اول (TP1): ...
هدف دوم (TP2): ...
هدف سوم (TP3): ...

چرا این سیگنال صادر شده؟
• [شاهد موافق ثبت‌شده توسط موتور]
ملاحظه مخالف ثبت‌شده: [در صورت وجود]

امتیاز کیفیت تحلیل: .../100 (این عدد احتمال برد نیست.)
وضعیت ثبت‌شده: ...
وضعیت اجرا: فقط پژوهشی؛ هیچ سفارشی اجرا نمی‌شود.
```


## Frozen scoring while indicator experiments are running

- Keep the engine's current provisional 100-point score model and configured minimum acceptance threshold unchanged until the indicator R&D experiments are completed, evaluated out of sample, and explicitly approved by the user.
- The current configured minimum is 70/100. Bot_Bale and ChatGPT must not add, remove, or reinterpret a second score threshold.
- Indicator research findings remain research-only and must not affect operational score weights, confirmations, confluence, BUY/SELL limits, or signal eligibility before approval.
- Display the engine score as analysis quality, never as win probability. Preserve the exact source value.
- Any proposed scoring change requires documented experiment results, out-of-sample validation, a before/after comparison, and explicit user approval.
