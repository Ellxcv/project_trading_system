from datetime import datetime, timezone
import unittest

from mt5_market_engine.mt5.market_data import server_from_timestamp, utc_from_timestamp


class TimeNormalizationTests(unittest.TestCase):
    def test_xm_server_timestamp_is_normalized_from_utc_plus_three(self) -> None:
        encoded_server_wall_clock = datetime(2026, 7, 20, 21, 23, tzinfo=timezone.utc).timestamp()
        server = server_from_timestamp(encoded_server_wall_clock, 180)
        normalized = utc_from_timestamp(encoded_server_wall_clock, 180)

        self.assertEqual(server.isoformat(), "2026-07-20T21:23:00+03:00")
        self.assertEqual(normalized.isoformat(), "2026-07-20T18:23:00+00:00")


if __name__ == "__main__":
    unittest.main()
