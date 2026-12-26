"""Per-chat signal display preferences; never changes engine or places orders."""
import json
import sqlite3

MARKETS = {"crypto":"کریپتو", "forex":"فارکس", "energy":"نفت و گاز",
           "metals":"فلزات", "indices":"شاخص‌ها"}

class MarketPreferences:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        with self.db:
            self.db.execute("CREATE TABLE IF NOT EXISTS market_preferences (platform TEXT, chat TEXT, user TEXT, market TEXT, enabled INTEGER NOT NULL, PRIMARY KEY(platform,chat,user,market))")

    def enabled(self, message):
        rows = self.db.execute("SELECT market,enabled FROM market_preferences WHERE platform=? AND chat=? AND user=?", (message.platform,message.chat_id,message.user_id))
        values = {k: True for k in MARKETS}
        values.update({k:bool(v) for k,v in rows if k in MARKETS})
        return values

    def set(self, message, market, enabled):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO market_preferences VALUES (?,?,?,?,?)",
                            (message.platform,message.chat_id,message.user_id,market,int(enabled)))

    def close(self):
        self.db.close()

    async def command(self, message):
        parts=(message.text or "").split()
        if len(parts)==1:
            values=self.enabled(message)
            return "انتخاب بازارهای نمایش سیگنال:\n"+"\n".join(f"{k}: {v} — {'روشن' if values[k] else 'خاموش'}" for k,v in MARKETS.items())+"\n/markets forex off یا /markets forex on"
        if len(parts)!=3 or parts[1].lower() not in MARKETS or parts[2].lower() not in ("on","off"):
            return "قالب: /markets [crypto|forex|energy|metals|indices] [on|off]"
        market=parts[1].lower()
        self.set(message,market,parts[2].lower()=="on")
        return "ترجیحات نمایش ذخیره شد. وضعیت آمادگی موتور تغییری نکرد."

def filter_signals(data, enabled):
    """Filter only explicitly classified signals. Unknown schema fails closed."""
    if isinstance(data,list):
        rows=data
        wrapper=None
    elif isinstance(data,dict) and isinstance(data.get("signals"),list):
        rows=data["signals"]
        wrapper=data
    else:
        raise ValueError("ساختار فهرست سیگنال‌ها مشخص نیست")
    kept=[]
    for row in rows:
        if not isinstance(row,dict):
            raise ValueError("ساختار سیگنال نامعتبر است")
        market=row.get("market")
        if not isinstance(market, str) or market.lower() not in MARKETS:
            # Unknown market classification is only shown when no market is disabled.
            # This avoids leaking a disabled market through an unclassified record.
            if all(enabled.get(key, False) for key in MARKETS):
                kept.append(row)
            continue
        if enabled[market.lower()]:
            kept.append(row)
    if wrapper is None:
        return kept
    # Do not expose unfiltered metadata that may contain other signals.
    return {"signals":kept}
