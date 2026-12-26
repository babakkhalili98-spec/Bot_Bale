import unittest
from types import SimpleNamespace
from bot_bale.market_preferences import MarketPreferences, filter_signals

class MarketPreferencesTest(unittest.TestCase):
    def test_isolation_and_filter(self):
        store=MarketPreferences(":memory:")
        a=SimpleNamespace(platform="bale",chat_id="1",user_id="a")
        b=SimpleNamespace(platform="bale",chat_id="1",user_id="b")
        store.set(a,"forex",False)
        self.assertFalse(store.enabled(a)["forex"])
        self.assertTrue(store.enabled(b)["forex"])
        self.assertEqual(filter_signals([{"market":"forex"},{"market":"crypto"}],store.enabled(a)),[{"market":"crypto"}])
        with self.assertRaises(ValueError):
            filter_signals([{"symbol":"UNKNOWN"}],store.enabled(a))
        store.close()
