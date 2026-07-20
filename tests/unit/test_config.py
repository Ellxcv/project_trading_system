import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from mt5_market_engine.config import load_settings


class ConfigTests(unittest.TestCase):
    def test_loads_toml_and_environment_credentials(self) -> None:
        content = b'''[market]\nsymbol="TEST"\ntimeframes=["M1"]\ntick_window_seconds=30\nhistory_days=5\nhistory_limit=10\n[market.candle_counts]\nM1=25\n[storage]\nroot="var"\n'''
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.toml"
            path.write_bytes(content)
            with patch.dict(os.environ, {"MT5_LOGIN": "12345", "MT5_SERVER": "Demo"}, clear=True):
                settings = load_settings(path)
        self.assertEqual(settings.market.symbol, "TEST")
        self.assertEqual(settings.market.candle_counts["M1"], 25)
        self.assertEqual(settings.credentials.login, 12345)
        self.assertEqual(settings.credentials.server, "Demo")


if __name__ == "__main__":
    unittest.main()

