import unittest
from datetime import datetime, timezone

from bot_bale.time_utils import normalize_timestamp, timestamp_to_iso8601


class TimestampNormalizationTests(unittest.TestCase):
    def test_epoch_seconds_and_milliseconds_are_equivalent(self):
        seconds = 1_798_761_600
        milliseconds = seconds * 1000
        expected = datetime.fromtimestamp(seconds, tz=timezone.utc)
        self.assertEqual(normalize_timestamp(seconds), expected)
        self.assertEqual(normalize_timestamp(milliseconds), expected)
        self.assertEqual(normalize_timestamp(str(seconds)), expected)
        self.assertEqual(normalize_timestamp(str(milliseconds)), expected)

    def test_iso8601_offsets_are_converted_to_utc(self):
        value = normalize_timestamp("2026-12-25T03:30:00+03:30")
        self.assertEqual(value, datetime(2026, 12, 25, 0, 0, tzinfo=timezone.utc))
        self.assertEqual(timestamp_to_iso8601(value), "2026-12-25T00:00:00.000Z")

    def test_naive_datetime_is_treated_as_utc(self):
        value = normalize_timestamp(datetime(2026, 12, 25, 12, 0))
        self.assertEqual(value.tzinfo, timezone.utc)

    def test_invalid_values_are_rejected(self):
        for value in ("", "not-a-date", True, object()):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_timestamp(value)

    def test_missing_value_uses_aware_utc_now(self):
        value = normalize_timestamp(None)
        self.assertIsNotNone(value.tzinfo)
        self.assertEqual(value.utcoffset().total_seconds(), 0)


if __name__ == "__main__":
    unittest.main()
